from typing import Any

from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import filters, mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.common.fields import CoordinatesSerializer
from apps.common.geo import point_from_lat_lng
from apps.common.permissions import IsMerchant
from apps.common.requests import current_user
from apps.common.services import save_instance
from apps.merchants import selectors, services
from apps.merchants.models import Merchant
from apps.merchants.serializers import (
    BusinessHoursSerializer,
    OwnedMerchantSerializer,
    PublicMerchantSerializer,
)


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("lat", float, description="Con `lng`: solo los que entregan ahí."),
            OpenApiParameter("lng", float),
        ]
    )
)
class PublicMerchantViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = PublicMerchantSerializer
    lookup_field = "slug"
    filter_backends = (filters.SearchFilter,)
    search_fields = ("name", "description", "products__name")

    def get_queryset(self) -> QuerySet[Merchant]:
        queryset = selectors.public_merchants()
        params = self.request.query_params
        if self.action == "list" and ("lat" in params or "lng" in params):
            point = CoordinatesSerializer(
                data={"latitude": params.get("lat"), "longitude": params.get("lng")}
            )
            point.is_valid(raise_exception=True)
            queryset = selectors.delivering_to(queryset, point_from_lat_lng(**point.validated_data))
        return queryset


class OwnedMerchantViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Comercios propios. No se eliminan desde la API (conservan el historial de pedidos)."""

    permission_classes = (IsMerchant,)
    serializer_class = OwnedMerchantSerializer

    def get_queryset(self) -> QuerySet[Merchant]:
        if getattr(self, "swagger_fake_view", False):
            return Merchant.objects.none()
        return (
            Merchant.objects.filter(owner=current_user(self.request))
            .prefetch_related("hours")
            .order_by("name", "id")
        )

    def perform_create(self, serializer: serializers.BaseSerializer) -> None:
        serializer.instance = save_instance(
            Merchant(owner=current_user(self.request)), **serializer.validated_data
        )

    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.instance = save_instance(instance, **serializer.validated_data)
        return Response(serializer.data)

    @extend_schema(
        request=BusinessHoursSerializer(many=True), responses=BusinessHoursSerializer(many=True)
    )
    @action(detail=True, methods=["put"], pagination_class=None)
    def hours(self, request: Request, pk: str | None = None) -> Response:
        """Reemplaza el horario semanal. Una lista vacía deja solo el interruptor manual."""
        merchant = self.get_object()
        slots = BusinessHoursSerializer(data=request.data, many=True)
        slots.is_valid(raise_exception=True)
        saved = services.set_business_hours(merchant=merchant, slots=slots.validated_data)
        return Response(BusinessHoursSerializer(saved, many=True).data)
