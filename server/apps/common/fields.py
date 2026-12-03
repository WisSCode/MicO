"""Campos de serializador reutilizables."""

from typing import Any

from django.conf import settings
from django.contrib.gis.geos import Point
from django.core.validators import FileExtensionValidator
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.common.geo import point_from_lat_lng


class CoordinatesSerializer(serializers.Serializer):
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)


@extend_schema_field(CoordinatesSerializer)
class LocationField(serializers.Field):
    """``{"latitude": .., "longitude": ..}`` en la API <-> ``Point`` en la base de datos."""

    def to_representation(self, value: Point) -> dict[str, float]:
        return {"latitude": value.y, "longitude": value.x}

    def to_internal_value(self, data: Any) -> Point:
        coordinates = CoordinatesSerializer(data=data)
        coordinates.is_valid(raise_exception=True)
        return point_from_lat_lng(**coordinates.validated_data)


def _validate_image_size(image: Any) -> None:
    limit: int = settings.MAX_IMAGE_UPLOAD_BYTES
    if image.size > limit:
        raise serializers.ValidationError(f"La imagen no puede superar {limit // 1024} KB.")


class ImageUploadField(serializers.ImageField):
    """Imagen JPG, PNG o WebP con tamaño limitado."""

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault(
            "validators",
            [FileExtensionValidator(["jpg", "jpeg", "png", "webp"]), _validate_image_size],
        )
        super().__init__(**kwargs)
