"""Configuración para desarrollo local."""

from .base import *  # noqa: F403

DEBUG = True
REFRESH_COOKIE_SECURE = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "0.0.0.0", "server"]  # noqa: S104
