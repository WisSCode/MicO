"""Configuración para la suite de pruebas."""

from .base import *  # noqa: F403

DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # solo tests: más rápido
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
