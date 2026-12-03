from rest_framework import serializers

from apps.addresses.models import Address
from apps.common.fields import LocationField


class AddressSerializer(serializers.ModelSerializer):
    location = LocationField()
    is_default = serializers.BooleanField(required=False)

    class Meta:
        model = Address
        fields = ("id", "label", "line", "reference", "location", "is_default")


class AddressUpdateSerializer(AddressSerializer):
    """La predeterminada se cambia con la acción ``set-default``."""

    is_default = serializers.BooleanField(read_only=True)
