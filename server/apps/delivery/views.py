"""Área del repartidor. Ningún endpoint expone las ubicaciones de otros repartidores."""

from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import CourierProfile
from apps.common.fields import CoordinatesSerializer
from apps.common.permissions import IsApprovedCourier, IsCourier
from apps.common.requests import current_user
from apps.common.services import save_instance
from apps.delivery import selectors, services
from apps.delivery.serializers import (
    AvailabilitySerializer,
    AvailableOrderSerializer,
    CourierProfileSerializer,
    NearbyQuerySerializer,
)
from apps.orders.models import Order
from apps.orders.selectors import orders_for_user
from apps.orders.serializers import OrderSerializer


def _profile(request: Request) -> CourierProfile:
    return CourierProfile.objects.get(user=current_user(request))


class ProfileView(APIView):
    permission_classes = (IsCourier,)

    @extend_schema(responses=CourierProfileSerializer)
    def get(self, request: Request) -> Response:
        return Response(CourierProfileSerializer(_profile(request)).data)

    @extend_schema(request=CourierProfileSerializer, responses=CourierProfileSerializer)
    def patch(self, request: Request) -> Response:
        data = CourierProfileSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        profile = save_instance(_profile(request), **data.validated_data)
        return Response(CourierProfileSerializer(profile).data)


class AvailabilityView(APIView):
    permission_classes = (IsApprovedCourier,)

    @extend_schema(request=AvailabilitySerializer, responses=CourierProfileSerializer)
    def put(self, request: Request) -> Response:
        data = AvailabilitySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile = services.set_availability(courier=_profile(request), **data.validated_data)
        return Response(CourierProfileSerializer(profile).data)


class LocationView(APIView):
    permission_classes = (IsApprovedCourier,)

    @extend_schema(request=CoordinatesSerializer, responses={204: None})
    def put(self, request: Request) -> Response:
        data = CoordinatesSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.update_location(courier=_profile(request), **data.validated_data)
        return Response(status=204)


@extend_schema(parameters=[NearbyQuerySerializer])
class AvailableOrderListView(generics.ListAPIView):
    """Pedidos listos y sin repartidor cerca de la última ubicación conocida."""

    permission_classes = (IsApprovedCourier,)
    serializer_class = AvailableOrderSerializer
    filter_backends = ()

    def get_queryset(self) -> QuerySet[Order]:
        if getattr(self, "swagger_fake_view", False):
            return Order.objects.none()
        query = NearbyQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        return selectors.ready_orders_near(courier=_profile(self.request), **query.validated_data)


class ClaimOrderView(APIView):
    permission_classes = (IsApprovedCourier,)

    @extend_schema(request=None, responses=OrderSerializer)
    def post(self, request: Request, order_id: int) -> Response:
        services.assign_courier(order_id=order_id, courier=_profile(request))
        order = orders_for_user(current_user(request)).get(pk=order_id)
        return Response(OrderSerializer(order, context={"request": request}).data)
