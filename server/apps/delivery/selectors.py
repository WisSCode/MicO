"""Consultas geoespaciales de reparto (PostGIS)."""

from datetime import timedelta

from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db.models import QuerySet
from django.utils import timezone

from apps.accounts.models import CourierProfile
from apps.common.models import ApprovalStatus
from apps.delivery.models import CourierLocation
from apps.orders.models import Order
from apps.orders.states import OrderStatus


def ready_orders_near(*, courier: CourierProfile, radius_m: int = 5000) -> QuerySet[Order]:
    """Pedidos listos y sin repartidor cuyo comercio está cerca del repartidor, del más cercano
    al más lejano. Sin ubicación conocida del repartidor no hay resultados."""
    last = (
        CourierLocation.objects.filter(courier=courier).values_list("location", flat=True).first()
    )
    if last is None:
        return Order.objects.none()
    return (
        Order.objects.filter(status=OrderStatus.READY, courier__isnull=True)
        .annotate(distance=Distance("merchant__location", last))
        .filter(distance__lte=D(m=radius_m))
        .select_related("merchant")
        .order_by("distance")
    )


def available_couriers_near(*, point: Point, radius_m: int = 3000) -> QuerySet[CourierProfile]:
    """Repartidores aprobados, disponibles y con ubicación reciente (el más cercano primero)."""
    cutoff = timezone.now() - timedelta(minutes=settings.COURIER_LOCATION_TTL_MINUTES)
    return (
        CourierProfile.objects.filter(
            approval_status=ApprovalStatus.APPROVED,
            availability=CourierProfile.Availability.AVAILABLE,
            last_location__updated_at__gte=cutoff,
        )
        .annotate(distance=Distance("last_location__location", point))
        .filter(distance__lte=D(m=radius_m))
        .select_related("user")
        .order_by("distance")
    )
