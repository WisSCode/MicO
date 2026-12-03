from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsCustomer
from apps.common.requests import current_user
from apps.orders.services import settle_simulated_payment
from apps.payments.models import Payment
from apps.payments.serializers import PaymentSerializer, SimulateSerializer


class PaymentDetailView(generics.RetrieveAPIView):
    """Pago de una compra propia."""

    permission_classes = (IsCustomer,)
    serializer_class = PaymentSerializer
    lookup_field = "checkout_id"

    def get_queryset(self) -> QuerySet[Payment]:
        if getattr(self, "swagger_fake_view", False):
            return Payment.objects.none()
        return Payment.objects.filter(checkout__customer=current_user(self.request))


class SimulatePaymentView(APIView):
    """Solo con pagos simulados: decide si el cobro se aprueba o se rechaza."""

    permission_classes = (IsCustomer,)

    @extend_schema(request=SimulateSerializer, responses=PaymentSerializer)
    def post(self, request: Request, checkout_id: int) -> Response:
        data = SimulateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payment = settle_simulated_payment(
            customer=current_user(request),
            checkout_id=checkout_id,
            **data.validated_data,
        )
        return Response(PaymentSerializer(payment).data)
