"""Pedidos. El estado solo cambia mediante acciones; no existe PATCH sobre un pedido.

Cada rol ve únicamente sus pedidos: los ajenos responden 404.
"""

from django.db.models import QuerySet
from django_filters import rest_framework as django_filters
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.common.exceptions import Conflict, NotFound
from apps.common.permissions import IsCustomer
from apps.common.requests import current_user
from apps.delivery.models import CourierLocation
from apps.orders import services
from apps.orders.models import Order
from apps.orders.selectors import orders_for_user
from apps.orders.serializers import (
    CheckoutRequestSerializer,
    CheckoutSerializer,
    CourierPositionSerializer,
    OrderSerializer,
    RouteSerializer,
    TransitionSerializer,
)
from apps.orders.states import ACTIVE_STATUSES, OrderStatus
from apps.routes.services import get_route


class OrderFilter(django_filters.FilterSet):  # type: ignore[misc]
    status = django_filters.ChoiceFilter(choices=OrderStatus.choices)
    active = django_filters.BooleanFilter(method="filter_active")

    class Meta:
        model = Order
        fields = ("status", "merchant")

    def filter_active(self, queryset: QuerySet[Order], name: str, value: bool) -> QuerySet[Order]:
        lookup = queryset.filter if value else queryset.exclude
        return lookup(status__in=ACTIVE_STATUSES)


_action_schema = extend_schema(request=TransitionSerializer, responses=OrderSerializer)


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderSerializer
    filterset_class = OrderFilter

    def get_queryset(self) -> QuerySet[Order]:
        if getattr(self, "swagger_fake_view", False):
            return Order.objects.none()
        return orders_for_user(current_user(self.request)).order_by("-created_at", "-id")

    def _transition(self, request: Request, to_status: str) -> Response:
        order = self.get_object()  # 404 si no es visible para el usuario
        data = TransitionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.transition_order(
            order_id=order.pk,
            to_status=to_status,
            actor=current_user(request),
            note=data.validated_data.get("note", ""),
        )
        return Response(self.get_serializer(self.get_object()).data)

    @_action_schema
    @action(detail=True, methods=["post"])
    def accept(self, request: Request, pk: str | None = None) -> Response:
        return self._transition(request, OrderStatus.ACCEPTED)

    @_action_schema
    @action(detail=True, methods=["post"])
    def prepare(self, request: Request, pk: str | None = None) -> Response:
        return self._transition(request, OrderStatus.PREPARING)

    @_action_schema
    @action(detail=True, methods=["post"])
    def ready(self, request: Request, pk: str | None = None) -> Response:
        return self._transition(request, OrderStatus.READY)

    @_action_schema
    @action(detail=True, methods=["post"], url_path="pick-up")
    def pick_up(self, request: Request, pk: str | None = None) -> Response:
        return self._transition(request, OrderStatus.ON_THE_WAY)

    @_action_schema
    @action(detail=True, methods=["post"])
    def deliver(self, request: Request, pk: str | None = None) -> Response:
        return self._transition(request, OrderStatus.DELIVERED)

    @_action_schema
    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk: str | None = None) -> Response:
        return self._transition(request, OrderStatus.CANCELLED)

    def _tracked_order(self) -> Order:
        """Pedido visible y en curso: terminado, ya no se puede seguir al repartidor."""
        order: Order = self.get_object()
        if order.status not in ACTIVE_STATUSES:
            raise Conflict("El pedido ya terminó.")
        return order

    def _courier_position(self, order: Order) -> CourierLocation | None:
        """Posición que el usuario puede ver ahora (misma regla que los eventos en vivo)."""
        user = current_user(self.request)
        if order.courier is None:
            return None
        if user.role == Role.CUSTOMER and order.status != OrderStatus.ON_THE_WAY:
            return None
        return CourierLocation.objects.filter(courier=order.courier).first()

    @extend_schema(responses=CourierPositionSerializer)
    @action(detail=True, url_path="courier-location")
    def courier_location(self, request: Request, pk: str | None = None) -> Response:
        position = self._courier_position(self._tracked_order())
        if position is None:
            raise NotFound("La ubicación del repartidor no está disponible.")
        return Response(CourierPositionSerializer(position).data)

    @extend_schema(responses=RouteSerializer)
    @action(detail=True)
    def route(self, request: Request, pk: str | None = None) -> Response:
        """Ruta pendiente. Los extremos los fija el servidor, no el cliente."""
        order = self._tracked_order()
        position = self._courier_position(order)
        if order.status == OrderStatus.ON_THE_WAY:
            origin = position.location if position else order.merchant.location
            destination = order.delivery_location
        elif position:  # el repartidor va a recoger
            origin, destination = position.location, order.merchant.location
        else:
            origin, destination = order.merchant.location, order.delivery_location
        return Response(RouteSerializer(get_route(origin=origin, destination=destination)).data)


class CheckoutView(APIView):
    """Convierte el carrito en una compra (un pedido por comercio)."""

    permission_classes = (IsCustomer,)

    @extend_schema(request=CheckoutRequestSerializer, responses={201: CheckoutSerializer})
    def post(self, request: Request) -> Response:
        data = CheckoutRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        checkout = services.place_order(customer=current_user(request), **data.validated_data)
        return Response(CheckoutSerializer(checkout, context={"request": request}).data, status=201)
