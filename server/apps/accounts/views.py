"""Autenticación: access token en el cuerpo, refresh token en cookie httpOnly."""

from typing import Any

from django.conf import settings
from django.contrib.auth import authenticate
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings as jwt_settings

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.serializers import (
    AccessSerializer,
    LoginSerializer,
    MeSerializer,
    MessageSerializer,
    RegisterSerializer,
    SessionSerializer,
    VerifyEmailSerializer,
)
from apps.common.requests import current_user
from apps.common.services import save_instance


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        token,
        max_age=int(jwt_settings.REFRESH_TOKEN_LIFETIME.total_seconds()),
        path=settings.REFRESH_COOKIE_PATH,
        secure=settings.REFRESH_COOKIE_SECURE,
        httponly=True,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
    )


def _session_response(request: Request, user: User) -> Response:
    access, refresh = services.issue_tokens(user)
    data = {"access": access, "user": MeSerializer(user, context={"request": request}).data}
    response = Response(data)
    _set_refresh_cookie(response, refresh)
    return response


class _SessionView(APIView):
    """Base de los endpoints que escriben o leen la cookie de sesión."""

    authentication_classes = ()
    permission_classes = (AllowAny,)
    throttle_classes: Any = (ScopedRateThrottle,)

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        super().initial(request, *args, **kwargs)
        # Defensa contra CSRF: un navegador siempre envía Origin en un POST entre sitios
        origin = request.headers.get("Origin")
        own_origin = f"{request.scheme}://{request.get_host()}"
        if origin and origin != own_origin and origin not in settings.CORS_ALLOWED_ORIGINS:
            raise PermissionDenied("Origen no permitido.")

    def get_authenticate_header(self, request: Request) -> str:
        return 'Bearer realm="api"'  # para responder 401 (y no 403) a credenciales inválidas


class RegisterView(_SessionView):
    throttle_scope = "register"

    @extend_schema(request=RegisterSerializer, responses={202: MessageSerializer})
    def post(self, request: Request) -> Response:
        data = RegisterSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.register_user(**data.validated_data)
        # Respuesta idéntica exista o no el correo
        detail = "Revisa tu correo para continuar con el registro."
        return Response({"detail": detail}, status=202)


class VerifyEmailView(_SessionView):
    throttle_scope = "verify"

    @extend_schema(request=VerifyEmailSerializer, responses=SessionSerializer)
    def post(self, request: Request) -> Response:
        data = VerifyEmailSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return _session_response(request, services.verify_email(**data.validated_data))


class LoginView(_SessionView):
    throttle_scope = "login"

    @extend_schema(request=LoginSerializer, responses=SessionSerializer)
    def post(self, request: Request) -> Response:
        data = LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = authenticate(
            request._request,
            username=data.validated_data["email"],
            password=data.validated_data["password"],
        )
        # Una cuenta sin confirmar responde igual que una clave errónea (no delata nada)
        if not isinstance(user, User) or user.email_pending:
            raise AuthenticationFailed(
                "Correo o contraseña incorrectos, o la cuenta aún no está confirmada.",
                "invalid_credentials",
            )
        return _session_response(request, user)


class RefreshView(_SessionView):
    throttle_scope = "refresh"

    @extend_schema(request=None, responses=AccessSerializer)
    def post(self, request: Request) -> Response:
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not raw:
            raise AuthenticationFailed("No hay una sesión activa.", "no_session")
        try:
            access, refresh = services.rotate_tokens(raw)
        except TokenError as exc:
            raise AuthenticationFailed("La sesión expiró.", "session_expired") from exc
        response = Response({"access": access})
        _set_refresh_cookie(response, refresh)
        return response


class LogoutView(_SessionView):
    throttle_classes = ()

    @extend_schema(request=None, responses={204: None})
    def post(self, request: Request) -> Response:
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw:
            services.revoke_token(raw)
        response = Response(status=204)
        response.delete_cookie(
            settings.REFRESH_COOKIE_NAME,
            path=settings.REFRESH_COOKIE_PATH,
            samesite=settings.REFRESH_COOKIE_SAMESITE,
        )
        return response


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = MeSerializer
    http_method_names = ("get", "patch", "head", "options")

    def get_object(self) -> User:
        return current_user(self.request)

    def perform_update(self, serializer: serializers.BaseSerializer) -> None:
        serializer.instance = save_instance(self.get_object(), **serializer.validated_data)
