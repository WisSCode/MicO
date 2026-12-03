from urllib.parse import urlencode

from django.conf import settings

from apps.accounts.models import User
from apps.accounts.tasks import send_email


def send_verification(user: User, *, uid: str, token: str) -> None:
    link = f"{settings.FRONTEND_URL}/verificar-correo?{urlencode({'uid': uid, 'token': token})}"
    send_email.delay(
        subject="Confirma tu cuenta de MicO",
        body=f"Para activar tu cuenta abre este enlace:\n\n{link}\n\n"
        "Si no creaste esta cuenta, ignora este mensaje.\n\n"
        f"uid: {uid}\ntoken: {token}\n",
        recipient=user.email,
    )


def send_account_exists(user: User) -> None:
    send_email.delay(
        subject="Ya tienes una cuenta en MicO",
        body="Alguien intentó registrarse con tu correo, pero ya tienes una cuenta.\n\n"
        f"Si fuiste tú, inicia sesión en {settings.FRONTEND_URL}. "
        "Si no, no tienes que hacer nada.\n",
        recipient=user.email,
    )
