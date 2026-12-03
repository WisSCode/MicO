from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import CourierProfile
from apps.common.fields import LocationField
from apps.orders.models import (
    Checkout,
    Order,
    OrderItem,
    OrderItemOption,
    OrderStatusChange,
    PaymentMethod,
)
from apps.orders.states import ACTION_BY_STATUS, allowed_actions
from apps.payments.models import PaymentStatus


class OrderItemOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItemOption
        fields = ("name", "price_delta")


class OrderItemSerializer(serializers.ModelSerializer):
    options = OrderItemOptionSerializer(many=True)

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "product",
            "product_name",
            "unit_price",
            "quantity",
            "notes",
            "line_total",
            "options",
        )


class StatusChangeSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusChange
        fields = ("from_status", "to_status", "note", "created_at")


class OrderCourierSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="user.display_name")
    phone = serializers.CharField(source="user.phone")

    class Meta:
        model = CourierProfile
        fields = ("name", "phone", "vehicle_type")


class OrderSerializer(serializers.ModelSerializer):
    merchant_name = serializers.CharField(source="merchant.name")
    merchant_location = LocationField(source="merchant.location")
    courier = OrderCourierSerializer(allow_null=True)
    delivery_location = LocationField()
    items = OrderItemSerializer(many=True)
    history = StatusChangeSerializer(many=True)
    allowed_actions = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id",
            "checkout",
            "status",
            "payment_method",
            "payment_status",
            "notes",
            "subtotal",
            "delivery_fee",
            "total",
            "merchant",
            "merchant_name",
            "merchant_location",
            "courier",
            "customer_name",
            "customer_phone",
            "delivery_label",
            "delivery_address",
            "delivery_reference",
            "delivery_location",
            "items",
            "history",
            "allowed_actions",
            "created_at",
        )

    @extend_schema_field(serializers.ChoiceField(choices=PaymentStatus.choices, allow_null=True))
    def get_payment_status(self, order: Order) -> str | None:
        payment = getattr(order.checkout, "payment", None)
        return payment.status if payment else None

    @extend_schema_field(
        serializers.ListField(child=serializers.ChoiceField(list(ACTION_BY_STATUS.values())))
    )
    def get_allowed_actions(self, order: Order) -> list[str]:
        return allowed_actions(
            status=order.status,
            role=self.context["request"].user.role,
            has_courier=order.courier_id is not None,
            paid=order.payment_method == PaymentMethod.CASH
            or self.get_payment_status(order) == PaymentStatus.SUCCEEDED,
        )


class CheckoutRequestSerializer(serializers.Serializer):
    address_id = serializers.IntegerField(min_value=1)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices)
    notes_by_merchant = serializers.DictField(
        child=serializers.CharField(max_length=300, allow_blank=True),
        required=False,
        help_text="Notas por id de comercio.",
    )

    def validate_notes_by_merchant(self, value: dict[str, str]) -> dict[int, str]:
        if not all(key.isdecimal() for key in value):
            raise serializers.ValidationError("Las claves deben ser ids de comercio.")
        return {int(key): note for key, note in value.items()}


class CheckoutSerializer(serializers.ModelSerializer):
    orders = OrderSerializer(many=True)

    class Meta:
        model = Checkout
        fields = ("id", "payment_method", "total", "orders", "created_at")


class TransitionSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=300, required=False, allow_blank=True)


class CourierPositionSerializer(serializers.Serializer):
    location = LocationField()
    updated_at = serializers.DateTimeField()


class RouteSerializer(serializers.Serializer):
    distance_m = serializers.IntegerField()
    duration_s = serializers.IntegerField()
    coordinates = serializers.ListField(
        child=serializers.ListField(child=serializers.FloatField()),
        help_text="Pares [longitud, latitud].",
    )
    estimated = serializers.BooleanField()
