"""Casos de uso de pagos. No conoce los estados de pedido: eso lo coordina ``orders``."""

from decimal import Decimal

from django.db import transaction

from apps.payments.models import Payment, PaymentStatus
from apps.payments.providers import provider_for


def start_payment(*, checkout_id: int, method: str, amount: Decimal) -> Payment:
    provider = provider_for(method)
    return Payment.objects.create(
        checkout_id=checkout_id,
        provider=provider.name,
        reference=provider.start(amount=amount),
        amount=amount,
    )


def mark_collected(*, checkout_id: int) -> None:
    """Efectivo cobrado: lo ya entregado."""
    Payment.objects.filter(
        checkout_id=checkout_id, provider="cash", status=PaymentStatus.PENDING
    ).update(status=PaymentStatus.SUCCEEDED)


@transaction.atomic
def refund(*, checkout_id: int, amount: Decimal) -> None:
    """Devuelve la parte de un pedido cancelado, si ya estaba cobrada."""
    payment = (
        Payment.objects.select_for_update()
        .filter(checkout_id=checkout_id, status=PaymentStatus.SUCCEEDED)
        .exclude(provider="cash")
        .first()
    )
    if payment is None:
        return
    amount = min(amount, payment.amount - payment.refunded_amount)
    method = payment.checkout.payment_method
    provider_for(method).refund(reference=payment.reference, amount=amount)
    payment.refunded_amount += amount
    if payment.refunded_amount == payment.amount:
        payment.status = PaymentStatus.REFUNDED
    payment.save(update_fields=["refunded_amount", "status", "updated_at"])
