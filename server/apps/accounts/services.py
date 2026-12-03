"""Casos de uso de cuentas y sesiones."""

from uuid import uuid4

from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts import emails
from apps.accounts.models import CourierProfile, Role, User
from apps.accounts.sessions import SESSION_CLAIM, is_revoked, revoke_session
from apps.accounts.verification import verification_tokens
from apps.common.exceptions import ValidationFailed

SELF_SERVICE_ROLES = (Role.CUSTOMER, Role.MERCHANT, Role.COURIER)


@transaction.atomic
def register_user(
    *,
    email: str,
    password: str,
    full_name: str,
    phone: str = "",
    role: str = Role.CUSTOMER,
    vehicle_type: str = CourierProfile.Vehicle.MOTORCYCLE,
) -> None:
    """Registro público. No devuelve nada ni falla si el correo ya existe: quien registra no
    puede saberlo, y el dueño del correo recibe el aviso correspondiente.

    La cuenta queda pendiente hasta confirmar el correo. Nunca crea administradores.
    """
    if role not in SELF_SERVICE_ROLES:
        raise ValidationError({"role": "Rol no permitido."})
    email = email.strip().lower()
    try:
        validate_password(password, User(email=email, full_name=full_name))
    except ValidationError as exc:
        raise ValidationError({"password": exc.messages}) from exc

    existing = User.objects.select_for_update().filter(email__iexact=email).first()
    if existing and not existing.email_pending:
        make_password(password)  # mismo coste que crear la cuenta (evita delatar por tiempo)
        emails.send_account_exists(existing)
        return
    if existing:
        existing.delete()  # un registro sin confirmar no reserva el correo

    user = User.objects.create_user(
        email, password, full_name=full_name, phone=phone, role=role, email_pending=True
    )
    if role == Role.COURIER:
        CourierProfile.objects.create(user=user, vehicle_type=vehicle_type)
    emails.send_verification(
        user,
        uid=urlsafe_base64_encode(str(user.pk).encode()),
        token=verification_tokens.make_token(user),
    )


@transaction.atomic
def verify_email(*, uid: str, token: str, password: str) -> User:
    """Activa la cuenta. Exige el enlace *y* la contraseña elegida: así nadie puede registrar
    el correo de otra persona y conseguir que esta active una cuenta con clave ajena."""
    invalid = ValidationFailed(
        "El enlace o la contraseña no son válidos.", code="invalid_verification"
    )
    try:
        pk = int(urlsafe_base64_decode(uid))
    except (ValueError, OverflowError) as exc:
        raise invalid from exc
    user = User.objects.select_for_update().filter(pk=pk, email_pending=True).first()
    if (
        user is None
        or not user.is_active
        or not verification_tokens.check_token(user, token)
        or not user.check_password(password)
    ):
        raise invalid
    user.email_pending = False
    user.save(update_fields=["email_pending", "updated_at"])
    return user


def issue_tokens(user: User, *, session_id: str | None = None) -> tuple[str, str]:
    """Devuelve ``(access, refresh)``. Sin ``session_id`` abre una sesión nueva."""
    refresh = RefreshToken.for_user(user)
    refresh[SESSION_CLAIM] = session_id or uuid4().hex  # el access lo hereda
    return str(refresh.access_token), str(refresh)


@transaction.atomic
def rotate_tokens(raw_refresh: str) -> tuple[str, str]:
    """Canjea un refresh token válido por un par nuevo e invalida el usado."""
    refresh = RefreshToken(raw_refresh)  # type: ignore[arg-type]  # firma, vigencia, lista negra
    session_id = refresh.payload.get(SESSION_CLAIM)
    if not session_id or is_revoked(session_id):
        raise TokenError("La sesión ya no es válida.")
    user = User.objects.filter(pk=refresh.payload["user_id"], is_active=True).first()
    if user is None:
        raise TokenError("Usuario inactivo o inexistente.")
    refresh.blacklist()
    return issue_tokens(user, session_id=session_id)


def revoke_token(raw_refresh: str) -> None:
    """Cierra la sesión (refresh y access). Un token ya inválido no es un error."""
    try:
        refresh = RefreshToken(raw_refresh)  # type: ignore[arg-type]
    except TokenError:
        return
    refresh.blacklist()
    if session_id := refresh.payload.get(SESSION_CLAIM):
        revoke_session(session_id)
