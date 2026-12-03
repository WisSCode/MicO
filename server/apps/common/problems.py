"""Formato de error uniforme (RFC 7807, ``application/problem+json``).

Ninguna respuesta expone trazas ni mensajes internos de excepciones inesperadas.
"""

from http import HTTPStatus
from typing import Any

from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.http import Http404, HttpRequest, JsonResponse
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.common.exceptions import Conflict, DomainError, Forbidden, NotFound, ValidationFailed

CONTENT_TYPE = "application/problem+json"

_DOMAIN_STATUS: tuple[tuple[type[DomainError], int], ...] = (
    (ValidationFailed, 400),
    (Forbidden, 403),
    (NotFound, 404),
    (Conflict, 409),
)


def problem(status: int, detail: str, code: str, errors: Any = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": HTTPStatus(status).phrase,
        "status": status,
        "detail": detail,
        "code": code,
    }
    if errors is not None:
        body["errors"] = errors
    return body


def _response(status: int, detail: str, code: str, errors: Any = None) -> Response:
    return Response(problem(status, detail, code, errors), status=status, content_type=CONTENT_TYPE)


def problem_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Traduce las excepciones conocidas. Las demás devuelven ``None`` y acaban en un 500."""
    if isinstance(exc, DomainError):
        status = next((s for cls, s in _DOMAIN_STATUS if isinstance(exc, cls)), 400)
        return _response(status, exc.message, exc.code)
    if isinstance(exc, DjangoValidationError):
        errors: Any = (
            exc.message_dict if hasattr(exc, "error_dict") else {"non_field_errors": exc.messages}
        )
        return _response(400, ValidationFailed.default_message, "validation_failed", errors)
    if isinstance(exc, ProtectedError | IntegrityError):
        return _response(409, Conflict.default_message, "conflict")

    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, PermissionDenied):
        exc = exceptions.PermissionDenied()
    if not isinstance(exc, exceptions.APIException):
        return None
    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, exceptions.ValidationError):
        errors = exc.detail if isinstance(exc.detail, dict) else {"non_field_errors": exc.detail}
        response.data = problem(400, ValidationFailed.default_message, "validation_failed", errors)
    else:
        detail = response.data.get("detail", "") if isinstance(response.data, dict) else ""
        code = getattr(detail, "code", None) or exc.default_code
        response.data = problem(response.status_code, str(detail), str(code))
    response.content_type = CONTENT_TYPE
    return response


def _json_problem(status: int, detail: str, code: str) -> JsonResponse:
    return JsonResponse(problem(status, detail, code), status=status, content_type=CONTENT_TYPE)


def not_found(request: HttpRequest, exception: Exception) -> JsonResponse:
    return _json_problem(404, NotFound.default_message, "not_found")


def server_error(request: HttpRequest) -> JsonResponse:
    return _json_problem(500, "Ocurrió un error inesperado.", "server_error")
