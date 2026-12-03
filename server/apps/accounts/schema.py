"""Describe en OpenAPI la autenticación propia (la misma cabecera Bearer de simplejwt)."""

from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme


class SessionJWTScheme(SimpleJWTScheme):  # type: ignore[no-untyped-call]
    target_class = "apps.accounts.authentication.SessionJWTAuthentication"
