"""Enrutamiento raíz del proyecto."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import URLPattern, URLResolver, include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.accounts import schema  # noqa: F401  (registra el esquema de autenticación)
from apps.accounts.admin_login import admin_login

urlpatterns: list[URLPattern | URLResolver] = [
    # Antes que admin.site.urls para que el login del panel pase por el límite de intentos
    path("admin/login/", admin_login),
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.common.urls")),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.merchants.urls")),
    path("api/v1/", include("apps.catalog.urls")),
    path("api/v1/", include("apps.addresses.urls")),
    path("api/v1/", include("apps.cart.urls")),
    path("api/v1/", include("apps.orders.urls")),
    path("api/v1/", include("apps.delivery.urls")),
    path("api/v1/", include("apps.realtime.urls")),
    path("api/v1/", include("apps.payments.urls")),
]

# Errores fuera de DRF también responden en formato problem+json
handler404 = "apps.common.problems.not_found"
handler500 = "apps.common.problems.server_error"

if settings.API_DOCS_ENABLED:
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    ]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
