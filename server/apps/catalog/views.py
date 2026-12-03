from typing import Any

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics
from rest_framework.permissions import AllowAny

from apps.catalog.models import Category, Option, OptionGroup, Product
from apps.catalog.serializers import (
    CategorySerializer,
    OwnedOptionGroupSerializer,
    OwnedOptionSerializer,
    OwnedProductSerializer,
    ProductSerializer,
)
from apps.common.models import ApprovalStatus
from apps.common.permissions import IsMerchant
from apps.common.requests import current_user
from apps.common.viewsets import ServiceModelViewSet
from apps.merchants.selectors import public_merchants


def _public_products() -> QuerySet[Product]:
    return (
        Product.objects.filter(is_available=True, merchant__approval_status=ApprovalStatus.APPROVED)
        .prefetch_related("option_groups__options")
        .order_by("merchant_id", "name", "id")
    )


class PublicProductListView(generics.ListAPIView):
    """Búsqueda de productos disponibles en comercios aprobados."""

    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = ProductSerializer
    filter_backends = (DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter)
    filterset_fields = ("merchant", "category")
    search_fields = ("name", "description")
    ordering_fields = ("name", "price")

    def get_queryset(self) -> QuerySet[Product]:
        return _public_products()


class MerchantProductListView(PublicProductListView):
    """Menú de un comercio."""

    def get_queryset(self) -> QuerySet[Product]:
        if getattr(self, "swagger_fake_view", False):
            return Product.objects.none()
        merchant = get_object_or_404(public_merchants(), slug=self.kwargs["slug"])
        return _public_products().filter(merchant=merchant)


class _OwnedViewSet(ServiceModelViewSet):
    """Recursos del catálogo: cada comerciante solo ve y modifica los suyos."""

    permission_classes = (IsMerchant,)
    model: Any
    owner_path: str
    prefetch: tuple[str, ...] = ()

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            return self.model.objects.none()
        return (
            self.model.objects.filter(**{self.owner_path: current_user(self.request).pk})
            .prefetch_related(*self.prefetch)
            .order_by("id")
        )


class CategoryViewSet(_OwnedViewSet):
    serializer_class = CategorySerializer
    model = Category
    owner_path = "merchant__owner"
    filterset_fields = ("merchant",)


class ProductViewSet(_OwnedViewSet):
    serializer_class = OwnedProductSerializer
    model = Product
    owner_path = "merchant__owner"
    prefetch = ("option_groups__options",)
    filterset_fields = ("merchant", "category", "is_available")


class OptionGroupViewSet(_OwnedViewSet):
    serializer_class = OwnedOptionGroupSerializer
    model = OptionGroup
    owner_path = "product__merchant__owner"
    prefetch = ("options",)
    filterset_fields = ("product",)


class OptionViewSet(_OwnedViewSet):
    serializer_class = OwnedOptionSerializer
    model = Option
    owner_path = "group__product__merchant__owner"
    filterset_fields = ("group",)
