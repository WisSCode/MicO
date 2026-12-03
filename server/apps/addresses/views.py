from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.addresses import services
from apps.addresses.models import Address
from apps.addresses.serializers import AddressSerializer, AddressUpdateSerializer
from apps.common.permissions import IsCustomer
from apps.common.requests import current_user


class AddressViewSet(viewsets.ModelViewSet):
    permission_classes = (IsCustomer,)
    http_method_names = ("get", "post", "patch", "delete", "head", "options")

    def get_queryset(self) -> QuerySet[Address]:
        if getattr(self, "swagger_fake_view", False):
            return Address.objects.none()
        return Address.objects.filter(user=current_user(self.request))

    def get_serializer_class(self) -> type[AddressSerializer]:
        return AddressUpdateSerializer if self.action == "partial_update" else AddressSerializer

    def perform_create(self, serializer: serializers.BaseSerializer) -> None:
        data = dict(serializer.validated_data)
        point = data.pop("location")
        serializer.instance = services.create_address(
            user=current_user(self.request), latitude=point.y, longitude=point.x, **data
        )

    def perform_update(self, serializer: serializers.BaseSerializer) -> None:
        serializer.instance = services.update_address(
            user=current_user(self.request),
            address_id=self.get_object().pk,
            **serializer.validated_data,
        )

    def perform_destroy(self, instance: Address) -> None:
        services.delete_address(user=current_user(self.request), address_id=instance.pk)

    @extend_schema(request=None, responses=AddressSerializer)
    @action(detail=True, methods=["post"], url_path="set-default")
    def set_default(self, request: Request, pk: str | None = None) -> Response:
        address = services.set_default_address(
            user=current_user(request), address_id=self.get_object().pk
        )
        return Response(AddressSerializer(address).data)
