"""Vistas transversales (salud del servicio)."""

from django.core.cache import cache
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    """Comprueba que PostgreSQL, PostGIS y Redis responden."""

    authentication_classes = ()
    permission_classes = (AllowAny,)

    @extend_schema(summary="Estado del servicio", responses={200: dict, 503: dict})
    def get(self, request: Request) -> Response:
        checks: dict[str, str] = {}

        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT postgis_version()")
                row = cursor.fetchone()
                checks["postgis"] = str(row[0]) if row else ""
            checks["database"] = "ok"
        except Exception:
            checks["database"] = "error"

        try:
            cache.set("health", "ok", timeout=5)
            checks["redis"] = "ok" if cache.get("health") == "ok" else "error"
        except Exception:
            checks["redis"] = "error"

        healthy = checks["database"] == "ok" and checks["redis"] == "ok"
        code = status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response({"status": "ok" if healthy else "degraded", "checks": checks}, status=code)
