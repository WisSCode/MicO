from django.urls import path

from apps.payments import views

urlpatterns = [
    path("payments/<int:checkout_id>/", views.PaymentDetailView.as_view(), name="payment"),
    path(
        "payments/<int:checkout_id>/simulate/",
        views.SimulatePaymentView.as_view(),
        name="payment-simulate",
    ),
]
