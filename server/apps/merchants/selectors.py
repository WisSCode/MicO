"""Consultas públicas de comercios."""

from django.contrib.gis.db.models import PointField
from django.contrib.gis.geos import Point
from django.db.models import BooleanField, F, Func, QuerySet, Value

from apps.common.models import ApprovalStatus
from apps.merchants.models import Merchant


def public_merchants() -> QuerySet[Merchant]:
    """Solo comercios aprobados."""
    return (
        Merchant.objects.filter(approval_status=ApprovalStatus.APPROVED)
        .prefetch_related("hours", "categories")
        .order_by("name", "id")
    )


def delivering_to(queryset: QuerySet[Merchant], point: Point) -> QuerySet[Merchant]:
    """Comercios cuyo radio de entrega cubre el punto (``ST_DWithin`` usa el índice espacial)."""
    covers = Func(
        F("location"),
        Value(point, output_field=PointField(geography=True)),
        F("delivery_radius_m"),
        function="ST_DWithin",
        output_field=BooleanField(),
    )
    return queryset.alias(covers=covers).filter(covers=True)
