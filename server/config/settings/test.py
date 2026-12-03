"""Configuración para la suite de pruebas."""

from .base import *  # noqa: F403

DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # solo tests: más rápido
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
CELERY_TASK_ALWAYS_EAGER = True  # las tareas se ejecutan en el acto
CELERY_TASK_EAGER_PROPAGATES = True
PAYMENTS_SIMULATED = True
ROUTING_URL = ""
