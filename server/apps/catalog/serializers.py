from typing import Any

from rest_framework import serializers

from apps.catalog.models import Category, Option, OptionGroup, Product
from apps.common.fields import ImageUploadField
from apps.merchants.models import Merchant


class OwnedRelatedField(serializers.PrimaryKeyRelatedField):
    """Relación que solo admite objetos del comerciante autenticado."""

    def __init__(self, *, model: Any, owner_path: str, **kwargs: Any) -> None:
        self.model = model
        self.owner_path = owner_path
        super().__init__(**kwargs)

    def get_queryset(self) -> Any:
        return self.model.objects.filter(**{self.owner_path: self.context["request"].user.pk})


class _FixedParentSerializer(serializers.ModelSerializer):
    """Impide mover un objeto a otro padre después de crearlo."""

    parent_field: str

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        parent = attrs.get(self.parent_field)
        if self.instance and parent and parent != getattr(self.instance, self.parent_field):
            raise serializers.ValidationError({self.parent_field: "No se puede cambiar."})
        return attrs


class CategorySerializer(_FixedParentSerializer):
    parent_field = "merchant"
    merchant = OwnedRelatedField(model=Merchant, owner_path="owner")

    class Meta:
        model = Category
        fields = ("id", "merchant", "name", "position")


class OptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Option
        fields = ("id", "name", "price_delta", "is_available")


class OptionGroupSerializer(serializers.ModelSerializer):
    options = OptionSerializer(many=True, read_only=True)

    class Meta:
        model = OptionGroup
        fields = ("id", "name", "min_select", "max_select", "options")


class OwnedOptionGroupSerializer(_FixedParentSerializer):
    parent_field = "product"
    product = OwnedRelatedField(model=Product, owner_path="merchant__owner")
    options = OptionSerializer(many=True, read_only=True)

    class Meta:
        model = OptionGroup
        fields = ("id", "product", "name", "min_select", "max_select", "options")


class OwnedOptionSerializer(_FixedParentSerializer):
    parent_field = "group"
    group = OwnedRelatedField(model=OptionGroup, owner_path="product__merchant__owner")

    class Meta:
        model = Option
        fields = ("id", "group", "name", "price_delta", "is_available")


class ProductSerializer(serializers.ModelSerializer):
    option_groups = OptionGroupSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = (
            "id",
            "merchant",
            "category",
            "name",
            "description",
            "price",
            "image",
            "is_available",
            "option_groups",
        )


class OwnedProductSerializer(_FixedParentSerializer):
    parent_field = "merchant"
    merchant = OwnedRelatedField(model=Merchant, owner_path="owner")
    category = OwnedRelatedField(
        model=Category, owner_path="merchant__owner", required=False, allow_null=True
    )
    image = ImageUploadField(required=False)
    option_groups = OptionGroupSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = ProductSerializer.Meta.fields
