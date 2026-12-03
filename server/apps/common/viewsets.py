"""Base para recursos CRUD cuyo guardado pasa por ``save_instance``."""

from typing import Any

from rest_framework import serializers, viewsets

from apps.common.services import save_instance


class ServiceModelViewSet(viewsets.ModelViewSet):
    http_method_names: Any = ("get", "post", "patch", "delete", "head", "options")

    def perform_create(self, serializer: serializers.BaseSerializer) -> None:
        model: Any = serializer.Meta.model  # type: ignore[attr-defined]
        serializer.instance = save_instance(model(), **serializer.validated_data)

    def perform_update(self, serializer: serializers.BaseSerializer) -> None:
        instance: Any = serializer.instance
        serializer.instance = save_instance(instance, **serializer.validated_data)
