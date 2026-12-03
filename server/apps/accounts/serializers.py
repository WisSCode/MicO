from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import CourierProfile, Role, User
from apps.accounts.services import SELF_SERVICE_ROLES
from apps.common.fields import ImageUploadField
from apps.merchants.models import Merchant


class CourierSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = CourierProfile
        fields = ("approval_status", "availability", "vehicle_type")


class MerchantSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Merchant
        fields = ("id", "name", "slug", "approval_status")


class MeSerializer(serializers.ModelSerializer):
    avatar = ImageUploadField(required=False)
    courier_profile = serializers.SerializerMethodField()
    merchants = MerchantSummarySerializer(many=True, read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "phone",
            "avatar",
            "role",
            "courier_profile",
            "merchants",
        )
        read_only_fields = ("id", "email", "role")

    @extend_schema_field(CourierSummarySerializer(allow_null=True))
    def get_courier_profile(self, user: User) -> Any:
        profile = getattr(user, "courier_profile", None)
        return CourierSummarySerializer(profile).data if profile else None


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    role = serializers.ChoiceField(
        choices=[(role.value, role.label) for role in SELF_SERVICE_ROLES], default=Role.CUSTOMER
    )
    vehicle_type = serializers.ChoiceField(choices=CourierProfile.Vehicle.choices, required=False)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


class VerifyEmailSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=32)
    token = serializers.CharField(max_length=100)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


class MessageSerializer(serializers.Serializer):
    detail = serializers.CharField()


class AccessSerializer(serializers.Serializer):
    access = serializers.CharField()


class SessionSerializer(AccessSerializer):
    user = MeSerializer()
