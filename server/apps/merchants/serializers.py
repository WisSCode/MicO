from rest_framework import serializers

from apps.catalog.models import Category
from apps.common.fields import ImageUploadField, LocationField
from apps.merchants.models import BusinessHours, Merchant


class BusinessHoursSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessHours
        fields = ("weekday", "opens_at", "closes_at")


class PublicCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "position")


class PublicMerchantSerializer(serializers.ModelSerializer):
    location = LocationField(read_only=True)
    hours = BusinessHoursSerializer(many=True, read_only=True)
    categories = PublicCategorySerializer(many=True, read_only=True)
    accepting_orders = serializers.BooleanField(source="is_accepting_orders", read_only=True)

    class Meta:
        model = Merchant
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "address_line",
            "location",
            "delivery_radius_m",
            "delivery_fee",
            "logo",
            "accepting_orders",
            "hours",
            "categories",
        )


class OwnedMerchantSerializer(serializers.ModelSerializer):
    location = LocationField()
    logo = ImageUploadField(required=False)
    delivery_radius_m = serializers.IntegerField(min_value=100, max_value=50_000, required=False)
    hours = BusinessHoursSerializer(many=True, read_only=True)

    class Meta:
        model = Merchant
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "phone",
            "address_line",
            "location",
            "delivery_radius_m",
            "delivery_fee",
            "logo",
            "is_open",
            "approval_status",
            "hours",
        )
        read_only_fields = ("slug", "approval_status")
