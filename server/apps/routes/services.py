"""Rutas calculadas por el servidor.

``ROUTING_URL`` apunta a un servicio compatible con la API de OSRM. Sin él (o si falla) se
devuelve una estimación en línea recta. A ese servicio solo viajan coordenadas.
"""

import json
from dataclasses import asdict, dataclass
from math import asin, cos, radians, sin, sqrt
from urllib.error import URLError
from urllib.request import Request, urlopen

import structlog
from django.conf import settings
from django.contrib.gis.geos import Point
from django.core.cache import cache

logger = structlog.get_logger("mico.routes")

CACHE_SECONDS = 60
TIMEOUT_SECONDS = 5
ESTIMATED_SPEED_M_S = 6.0  # ~22 km/h en ciudad


@dataclass(frozen=True)
class Route:
    distance_m: int
    duration_s: int
    # Lista de [longitud, latitud], el orden de GeoJSON
    coordinates: list[list[float]]
    estimated: bool


def _straight_line(origin: Point, destination: Point) -> Route:
    lat1, lat2 = radians(origin.y), radians(destination.y)
    a = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(radians(destination.x - origin.x) / 2) ** 2
    )
    distance = 2 * 6_371_000 * asin(sqrt(a))
    return Route(
        distance_m=round(distance),
        duration_s=round(distance / ESTIMATED_SPEED_M_S),
        coordinates=[[origin.x, origin.y], [destination.x, destination.y]],
        estimated=True,
    )


def _from_provider(base_url: str, origin: Point, destination: Point) -> Route:
    path = f"{origin.x:.5f},{origin.y:.5f};{destination.x:.5f},{destination.y:.5f}"
    url = f"{base_url}/route/v1/driving/{path}?overview=full&geometries=geojson"
    request = Request(url, headers={"User-Agent": "delivery-routing/1.0"})  # noqa: S310
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 (URL de settings)
        best = json.load(response)["routes"][0]
    return Route(
        distance_m=round(best["distance"]),
        duration_s=round(best["duration"]),
        coordinates=best["geometry"]["coordinates"],
        estimated=False,
    )


def get_route(*, origin: Point, destination: Point) -> Route:
    base_url: str = settings.ROUTING_URL
    if not base_url:
        return _straight_line(origin, destination)
    key = f"route:{origin.x:.4f},{origin.y:.4f}:{destination.x:.4f},{destination.y:.4f}"
    if cached := cache.get(key):
        return Route(**cached)
    try:
        route = _from_provider(base_url, origin, destination)
    except (URLError, TimeoutError, ValueError, KeyError, IndexError) as exc:
        logger.warning("routing_provider_failed", error=type(exc).__name__)
        return _straight_line(origin, destination)
    cache.set(key, asdict(route), timeout=CACHE_SECONDS)
    return route
