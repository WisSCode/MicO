"""Proveedores de pago. Una pasarela real se añade implementando ``PaymentProvider``."""

from decimal import Decimal
from typing import Protocol
from uuid import uuid4

from django.conf import settings

from apps.common.exceptions import ValidationFailed


class PaymentProvider(Protocol):
    name: str

    def start(self, *, amount: Decimal) -> str:
        """Inicia el cobro y devuelve la referencia del proveedor."""
        ...

    def refund(self, *, reference: str, amount: Decimal) -> None: ...


class CashProvider:
    """Se cobra en la entrega: no hay nada que iniciar ni devolver."""

    name = "cash"

    def start(self, *, amount: Decimal) -> str:
        return ""

    def refund(self, *, reference: str, amount: Decimal) -> None:
        return None


class SimulatedProvider:
    """Sustituye a tarjeta y Yappy en desarrollo: el resultado se decide por la API."""

    name = "simulated"

    def start(self, *, amount: Decimal) -> str:
        return f"sim_{uuid4().hex}"

    def refund(self, *, reference: str, amount: Decimal) -> None:
        return None


def provider_for(method: str) -> PaymentProvider:
    if method == "cash":
        return CashProvider()
    if settings.PAYMENTS_SIMULATED:
        return SimulatedProvider()
    raise ValidationFailed("Este método de pago aún no está disponible.")
