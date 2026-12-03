"""Configuración base compartida por todos los entornos."""

from datetime import timedelta
from pathlib import Path

import environ

from config.observability import init_sentry, logging_config

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR.parent / ".env")  # .env en la raíz del repositorio (si existe)

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])
# Swagger/OpenAPI públicos solo en desarrollo, salvo que se habilite explícitamente
API_DOCS_ENABLED = env.bool("API_DOCS_ENABLED", default=DEBUG)

INSTALLED_APPS = [
    "daphne",  # primero: hace que runserver sirva ASGI
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    # Terceros
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "corsheaders",
    "django_filters",
    "channels",
    # Apps del proyecto
    "apps.common",
    "apps.accounts",
    "apps.merchants",
    "apps.catalog",
    "apps.addresses",
    "apps.cart",
    "apps.orders",
    "apps.delivery",
    "apps.payments",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "apps.common.middleware.RequestLogMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.csp",
            ],
        },
    },
]

# Base de datos: PostgreSQL + PostGIS. Formato: postgis://usuario:clave@host:puerto/base
DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["CONN_MAX_AGE"] = 60
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Caché (y más adelante Channels y Celery) sobre Redis
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("REDIS_URL", default="redis://localhost:6379/0"),
    }
}

# --- Tiempo real (Channels) y tareas (Celery), ambos sobre Redis ---
REDIS_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [REDIS_URL]},
    }
}
CELERY_BROKER_URL = REDIS_URL
CELERY_TASK_IGNORE_RESULT = True
CELERY_WORKER_HIJACK_ROOT_LOGGER = False  # conserva el formato de structlog
CELERY_BEAT_SCHEDULE = {
    "expire-pending-orders": {
        "task": "apps.orders.tasks.expire_pending_orders",
        "schedule": 60.0,
    },
    "cleanup-accounts": {
        "task": "apps.accounts.tasks.cleanup_accounts",
        "schedule": 24 * 60 * 60.0,
    },
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es"
TIME_ZONE = "America/Panama"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# CORS: solo los orígenes del frontend
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=["http://localhost:5173"])
CORS_ALLOW_CREDENTIALS = True

CORS_EXPOSE_HEADERS = ["X-Request-ID", "Retry-After"]

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.SessionJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.DefaultPagination",
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "EXCEPTION_HANDLER": "apps.common.problems.problem_exception_handler",
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
    # Límite de intentos por IP en la autenticación (API y panel de administración)
    "DEFAULT_THROTTLE_RATES": {
        "login": env("THROTTLE_LOGIN", default="5/min"),
        "register": env("THROTTLE_REGISTER", default="10/hour"),
        "refresh": env("THROTTLE_REFRESH", default="30/min"),
        "verify": env("THROTTLE_VERIFY", default="10/min"),
        "admin_login": env("THROTTLE_ADMIN_LOGIN", default="5/min"),
    },
    # Proxies delante de la aplicación (0 = ignorar X-Forwarded-For, que es falsificable)
    "NUM_PROXIES": env.int("NUM_PROXIES", default=0),
}

# --- Autenticación JWT ---
# El access token viaja en la cabecera Authorization; el refresh, en una cookie httpOnly.
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("JWT_ACCESS_MINUTES", default=15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_DAYS", default=7)),
    "UPDATE_LAST_LOGIN": True,
}
REFRESH_COOKIE_NAME = "mico_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth/"
REFRESH_COOKIE_SECURE = True  # dev.py lo desactiva (HTTP local)
REFRESH_COOKIE_SAMESITE = env("REFRESH_COOKIE_SAMESITE", default="Lax")

# --- Correo ---
# smtp://usuario:clave@host:587 (smtp+tls:// para TLS); consolemail:// lo imprime en los logs
_email = env.email_url("EMAIL_URL", default="consolemail://")
_smtp_options = {
    "host": _email.get("EMAIL_HOST"),
    "port": _email.get("EMAIL_PORT"),
    "username": _email.get("EMAIL_HOST_USER"),
    "password": _email.get("EMAIL_HOST_PASSWORD"),
    "use_tls": _email.get("EMAIL_USE_TLS", False),
    "use_ssl": _email.get("EMAIL_USE_SSL", False),
    "timeout": 10,
}
MAILERS = {
    "default": {
        "BACKEND": _email["EMAIL_BACKEND"],
        "OPTIONS": _smtp_options if _email["EMAIL_BACKEND"].endswith("smtp.EmailBackend") else {},
    }
}
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="MicO <no-reply@mico.test>")
# URL de la web, usada en los enlaces de los correos
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173").rstrip("/")

SPECTACULAR_SETTINGS = {
    "TITLE": "MicO API",
    "DESCRIPTION": "API de la plataforma de delivery MicO.",
    "VERSION": "0.3.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": "/api/v1",
    "ENUM_NAME_OVERRIDES": {
        "OrderStatusEnum": "apps.orders.states.OrderStatus",
        "ApprovalStatusEnum": "apps.common.models.ApprovalStatus",
        "PaymentStatusEnum": "apps.payments.models.PaymentStatus",
        "PaymentMethodEnum": "apps.orders.models.PaymentMethod",
        "AvailabilityEnum": "apps.accounts.models.CourierProfile.Availability",
        "SettableAvailabilityEnum": "apps.delivery.serializers.SETTABLE_AVAILABILITY",
        "VehicleTypeEnum": "apps.accounts.models.CourierProfile.Vehicle",
    },
}

# --- Observabilidad ---
LOGGING = logging_config(
    json_logs=env.bool("LOG_JSON", default=not DEBUG), level=env("LOG_LEVEL", default="INFO")
)
init_sentry(
    dsn=env("SENTRY_DSN", default=""),
    environment=env("SENTRY_ENVIRONMENT", default="development" if DEBUG else "production"),
    traces_sample_rate=env.float("SENTRY_TRACES_SAMPLE_RATE", default=0.0),
)

# --- Reglas de negocio configurables ---
# Una ubicación de repartidor más antigua que esto se considera inactiva
COURIER_LOCATION_TTL_MINUTES = 5
# Tope de unidades por línea del carrito
CART_MAX_LINE_QUANTITY = 50
# Minutos que un pedido puede esperar a que el comercio lo acepte
ORDER_PENDING_TIMEOUT_MINUTES = env.int("ORDER_PENDING_TIMEOUT_MINUTES", default=15)
# Separación mínima entre posiciones enviadas por WebSocket
WS_LOCATION_MIN_INTERVAL_SECONDS = 2.0
# Servicio de rutas compatible con OSRM; vacío = estimación en línea recta
ROUTING_URL = env("ROUTING_URL", default="").rstrip("/")
# Tarjeta y Yappy simulados (sin cobro real). Nunca activar en producción
PAYMENTS_SIMULATED = env.bool("PAYMENTS_SIMULATED", default=DEBUG)
# Tamaño máximo de las imágenes subidas
MAX_IMAGE_UPLOAD_BYTES = 2 * 1024 * 1024
