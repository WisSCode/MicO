"""Revocación de sesiones.

Todos los tokens de una sesión comparten el identificador ``sid`` (se conserva al rotar). Al
cerrar sesión se anota en Redis y el servidor deja de aceptar cualquier access token suyo.
"""

from django.core.cache import cache
from rest_framework_simplejwt.settings import api_settings

SESSION_CLAIM = "sid"


def _key(session_id: str) -> str:
    return f"revoked-session:{session_id}"


def revoke_session(session_id: str) -> None:
    ttl = int(api_settings.REFRESH_TOKEN_LIFETIME.total_seconds())
    cache.set(_key(session_id), True, timeout=ttl)


def is_revoked(session_id: str) -> bool:
    return bool(cache.get(_key(session_id)))
