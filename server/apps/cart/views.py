"""Carrito del cliente. Todas las respuestas devuelven el carrito completo recalculado."""

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cart import services
from apps.cart.serializers import AddItemSerializer, CartSerializer, QuantitySerializer
from apps.common.permissions import IsCustomer
from apps.common.requests import current_user


def _cart_response(request: Request, status: int = 200) -> Response:
    cart = services.get_or_create_cart(current_user(request))
    return Response(CartSerializer(cart).data, status=status)


class CartView(APIView):
    permission_classes = (IsCustomer,)

    @extend_schema(responses=CartSerializer)
    def get(self, request: Request) -> Response:
        return _cart_response(request)

    @extend_schema(responses=CartSerializer)
    def delete(self, request: Request) -> Response:
        services.clear_cart(user=current_user(request))
        return _cart_response(request)


class CartItemListView(APIView):
    permission_classes = (IsCustomer,)

    @extend_schema(request=AddItemSerializer, responses={201: CartSerializer})
    def post(self, request: Request) -> Response:
        data = AddItemSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.add_item(user=current_user(request), **data.validated_data)
        return _cart_response(request, status=201)


class CartItemDetailView(APIView):
    permission_classes = (IsCustomer,)

    @extend_schema(request=QuantitySerializer, responses=CartSerializer)
    def patch(self, request: Request, item_id: int) -> Response:
        data = QuantitySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.set_item_quantity(
            user=current_user(request), item_id=item_id, quantity=data.validated_data["quantity"]
        )
        return _cart_response(request)

    @extend_schema(responses=CartSerializer)
    def delete(self, request: Request, item_id: int) -> Response:
        services.remove_item(user=current_user(request), item_id=item_id)
        return _cart_response(request)
