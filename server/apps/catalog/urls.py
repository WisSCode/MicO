from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.catalog import views

router = SimpleRouter()
router.register("merchant/categories", views.CategoryViewSet, basename="category")
router.register("merchant/products", views.ProductViewSet, basename="owned-product")
router.register("merchant/option-groups", views.OptionGroupViewSet, basename="option-group")
router.register("merchant/options", views.OptionViewSet, basename="option")

urlpatterns = [
    path("products/", views.PublicProductListView.as_view(), name="product-list"),
    path(
        "merchants/<slug:slug>/products/",
        views.MerchantProductListView.as_view(),
        name="merchant-products",
    ),
    *router.urls,
]
