from django.contrib.auth.tokens import PasswordResetTokenGenerator

from apps.accounts.models import User


class _EmailVerificationTokenGenerator(PasswordResetTokenGenerator):
    """Enlace firmado, con caducidad (``PASSWORD_RESET_TIMEOUT``) y de un solo uso: deja de
    valer al confirmar la cuenta o si cambia su contraseña."""

    key_salt = "apps.accounts.verification"

    def _make_hash_value(self, user: User, timestamp: int) -> str:
        return f"{super()._make_hash_value(user, timestamp)}{user.email_pending}"


verification_tokens = _EmailVerificationTokenGenerator()
