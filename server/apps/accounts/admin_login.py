"""Límite de intentos por IP para el inicio de sesión del panel de administración."""

from typing import Any

from django.contrib import admin
from django.http import HttpRequest, HttpResponse
from rest_framework.throttling import SimpleRateThrottle


class AdminLoginThrottle(SimpleRateThrottle):
    scope = "admin_login"

    def get_cache_key(self, request: Any, view: Any) -> str:
        return f"throttle_{self.scope}_{self.get_ident(request)}"


def admin_login(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        throttle = AdminLoginThrottle()
        if not throttle.allow_request(request, None):  # type: ignore[arg-type]
            response = HttpResponse(
                "Demasiados intentos. Espera antes de volver a intentarlo.",
                status=429,
                content_type="text/plain; charset=utf-8",
            )
            response["Retry-After"] = str(int(throttle.wait() or 60))
            return response
    return admin.site.login(request)
