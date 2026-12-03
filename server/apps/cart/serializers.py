from decimal import Decimal
from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.cart.models import Cart, CartItem
from apps.catalog.serializers import OptionSerializer
from apps.catalog.services import unit_price


def _money() -> serializers.DecimalField:
    return serializers.DecimalField(max_digits=10, decimal_places=2)


def _line_total(item: CartItem) -> Decimal:
    return unit_price(item.product, item.options.all()) * item.quantity


class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name")
    merchant_id = serializers.IntegerField(source="product.merchant_id")
    merchant_name = serializers.CharField(source="product.merchant.name")
    is_available = serializers.BooleanField(source="product.is_available")
    options = OptionSerializer(many=True)
    unit_price = serializers.SerializerMethodField()
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = (
            "id",
            "product",
            "product_name",
            "merchant_id",
            "merchant_name",
            "is_available",
            "quantity",
            "notes",
            "options",
            "unit_price",
            "line_total",
        )

    @extend_schema_field(_money())
    def get_unit_price(self, item: CartItem) -> str:
        return f"{unit_price(item.product, item.options.all()):.2f}"

    @extend_schema_field(_money())
    def get_line_total(self, item: CartItem) -> str:
        return f"{_line_total(item):.2f}"


class CartSerializer(serializers.ModelSerializer):
    items = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ("items", "subtotal")

    def _items(self, cart: Cart) -> list[CartItem]:
        return list(cart.items.select_related("product__merchant").prefetch_related("options"))

    @extend_schema_field(CartItemSerializer(many=True))
    def get_items(self, cart: Cart) -> Any:
        return CartItemSerializer(self._items(cart), many=True).data

    @extend_schema_field(_money())
    def get_subtotal(self, cart: Cart) -> str:
        return f"{sum((_line_total(item) for item in self._items(cart)), Decimal('0')):.2f}"


class AddItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, default=1)
    option_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, max_length=50
    )
    notes = serializers.CharField(max_length=200, required=False, allow_blank=True)


class QuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=0, help_text="0 elimina la línea.")
