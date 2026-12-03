from rest_framework.routers import SimpleRouter

from apps.merchants import views

router = SimpleRouter()
router.register("merchants", views.PublicMerchantViewSet, basename="merchant")
router.register("merchant/stores", views.OwnedMerchantViewSet, basename="store")

urlpatterns = router.urls
