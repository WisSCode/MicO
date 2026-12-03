"""Configuración para producción: seguridad endurecida.

Requiere definir ALLOWED_HOSTS y el resto de variables de entorno (ver .env.example).
"""

from django.utils.csp import CSP

from .base import *  # noqa: F403
from .base import MIDDLEWARE, env

DEBUG = False
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")  # obligatorio: sin valor por defecto
# Swagger cerrado por defecto en producción (abrirlo exige relajar la CSP)
API_DOCS_ENABLED = env.bool("API_DOCS_ENABLED", default=False)

PAYMENTS_SIMULATED = False  # en producción no existen cobros simulados

# --- HTTPS y cookies ---
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# --- Content Security Policy (nativa de Django) ---
# La API devuelve JSON, así que la política parte de «nada permitido». Solo se habilita
# lo que necesita el panel de administración (scripts propios con nonce y mapas OSM).
MIDDLEWARE = [*MIDDLEWARE, "django.middleware.csp.ContentSecurityPolicyMiddleware"]
_CSP = {
    "default-src": [CSP.NONE],
    "script-src": [CSP.SELF, CSP.NONCE, "https://cdn.jsdelivr.net"],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE, "https://cdn.jsdelivr.net"],
    "img-src": [CSP.SELF, "data:", "https://*.openstreetmap.org"],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
}
# Con CSP_REPORT_ONLY=True la política solo se reporta (útil para probar sin bloquear nada)
if env.bool("CSP_REPORT_ONLY", default=False):
    SECURE_CSP_REPORT_ONLY = _CSP
else:
    SECURE_CSP = _CSP
