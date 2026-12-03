from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import CourierProfile
from apps.common.fields import LocationField
from apps.common.geo import to_meters
from apps.orders.models import Order


class CourierProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourierProfile
        fields = ("approval_status", "availability", "vehicle_type")
        read_only_fields = ("approval_status", "availability")


# Estados que el repartidor puede elegir («ocupado» lo pone el sistema)
SETTABLE_AVAILABILITY = [
    (CourierProfile.Availability.AVAILABLE.value, "Disponible"),
    (CourierProfile.Availability.OFFLINE.value, "Fuera de línea"),
]


class AvailabilitySerializer(serializers.Serializer):
    availability = serializers.ChoiceField(choices=SETTABLE_AVAILABILITY)


class AvailableOrderSerializer(serializers.ModelSerializer):
    """Datos para decidir si tomar un pedido: sin información personal del cliente."""

    merchant_name = serializers.CharField(source="merchant.name")
    pickup_address = serializers.CharField(source="merchant.address_line")
    pickup_location = LocationField(source="merchant.location")
    distance_m = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id",
            "merchant_name",
            "pickup_address",
            "pickup_location",
            "distance_m",
            "delivery_fee",
            "created_at",
        )

    @extend_schema_field(serializers.IntegerField())
    def get_distance_m(self, order: Any) -> int:
        return round(to_meters(order.distance))


class NearbyQuerySerializer(serializers.Serializer):
    radius_m = serializers.IntegerField(min_value=100, max_value=10_000, default=5000)
