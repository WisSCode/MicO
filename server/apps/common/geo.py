"""Utilidades geográficas. Todas las coordenadas usan WGS 84 (SRID 4326)."""

from decimal import Decimal
from typing import Any

from django.contrib.gis.geos import Point

from apps.common.exceptions import ValidationFailed

SRID = 4326


def point_from_lat_lng(latitude: float | Decimal | str, longitude: float | Decimal | str) -> Point:
    """Crea un ``Point`` validando rangos. Nota: GEOS usa el orden (longitud, latitud)."""
    try:
        lat = float(latitude)
        lng = float(longitude)
    except (TypeError, ValueError) as exc:
        raise ValidationFailed("Las coordenadas deben ser numéricas.") from exc
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ValidationFailed("Las coordenadas están fuera de rango.")
    return Point(lng, lat, srid=SRID)


def to_meters(value: Any) -> float:
    """Convierte el resultado de una anotación ``Distance`` (medida GIS o número) a metros."""
    return float(value.m) if hasattr(value, "m") else float(value)
