from typing import Any

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from apps.accounts.sessions import SESSION_CLAIM, is_revoked


class SessionJWTAuthentication(JWTAuthentication):
    """JWT que además rechaza los tokens de sesiones ya cerradas."""

    def get_validated_token(self, raw_token: bytes) -> Any:
        token = super().get_validated_token(raw_token)
        session_id = token.get(SESSION_CLAIM)
        if not session_id or is_revoked(session_id):
            raise InvalidToken("La sesión ya no es válida.")
        return token
