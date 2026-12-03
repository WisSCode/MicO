from django.urls import path

from apps.delivery import views

urlpatterns = [
    path("courier/profile/", views.ProfileView.as_view(), name="courier-profile"),
    path("courier/availability/", views.AvailabilityView.as_view(), name="courier-availability"),
    path("courier/location/", views.LocationView.as_view(), name="courier-location"),
    path(
        "courier/available-orders/",
        views.AvailableOrderListView.as_view(),
        name="courier-available-orders",
    ),
    path(
        "courier/orders/<int:order_id>/claim/",
        views.ClaimOrderView.as_view(),
        name="courier-claim",
    ),
]
