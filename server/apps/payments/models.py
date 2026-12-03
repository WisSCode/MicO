from django.db import models
from django.db.models import F, Q

from apps.common.models import TimeStampedModel


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "Pendiente"
    SUCCEEDED = "succeeded", "Pagado"
    FAILED = "failed", "Fallido"
    REFUNDED = "refunded", "Reembolsado"


class Payment(TimeStampedModel):
    """Cobro de una compra completa. Nunca guarda datos de tarjetas."""

    checkout = models.OneToOneField(
        "orders.Checkout", on_delete=models.PROTECT, related_name="payment"
    )
    provider = models.CharField("proveedor", max_length=30)
    reference = models.CharField("referencia del proveedor", max_length=100, blank=True)
    amount = models.DecimalField("importe", max_digits=10, decimal_places=2)
    refunded_amount = models.DecimalField("reembolsado", max_digits=10, decimal_places=2, default=0)
    status = models.CharField(
        "estado", max_length=20, choices=PaymentStatus, default=PaymentStatus.PENDING
    )

    class Meta:
        verbose_name = "pago"
        verbose_name_plural = "pagos"
        constraints = [
            models.CheckConstraint(
                condition=Q(refunded_amount__gte=0) & Q(refunded_amount__lte=F("amount")),
                name="payment_refund_within_amount",
            )
        ]

    def __str__(self) -> str:
        return f"Pago de la compra #{self.checkout_id}"
