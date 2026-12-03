from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import send_mail

from apps.accounts.models import User


def send_verification(user: User, *, uid: str, token: str) -> None:
    link = f"{settings.FRONTEND_URL}/verificar-correo?{urlencode({'uid': uid, 'token': token})}"
    send_mail(
        "Confirma tu cuenta de MicO",
        f"Para activar tu cuenta abre este enlace:\n\n{link}\n\n"
        "Si no creaste esta cuenta, ignora este mensaje.\n\n"
        f"uid: {uid}\ntoken: {token}\n",
        None,
        [user.email],
    )


def send_account_exists(user: User) -> None:
    send_mail(
        "Ya tienes una cuenta en MicO",
        "Alguien intentó registrarse con tu correo, pero ya tienes una cuenta.\n\n"
        f"Si fuiste tú, inicia sesión en {settings.FRONTEND_URL}. "
        "Si no, no tienes que hacer nada.\n",
        None,
        [user.email],
    )
