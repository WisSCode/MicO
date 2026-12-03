"""Registro estructurado de cada petición, sin datos personales."""

import re
import time
import uuid
from collections.abc import Callable

import structlog
from django.http import HttpRequest, HttpResponse

logger = structlog.get_logger("mico.request")

_VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9-]{8,64}")


class RequestLogMiddleware:
    """Asigna un ``X-Request-ID`` y registra método, ruta, estado, duración y usuario."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if _VALID_REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        start = time.perf_counter()
        response = self.get_response(request)
        user = getattr(request, "user", None)
        logger.info(
            "request",
            method=request.method,
            path=request.path,  # sin query string: puede contener datos del usuario
            status=response.status_code,
            duration_ms=round((time.perf_counter() - start) * 1000, 1),
            user_id=user.pk if user and user.is_authenticated else None,
        )
        response["X-Request-ID"] = request_id
        return response
