"""Casos de uso de comercios."""

from collections.abc import Iterable
from datetime import time
from itertools import pairwise
from typing import TypedDict

from django.db import transaction

from apps.common.exceptions import ValidationFailed
from apps.merchants.models import BusinessHours, Merchant


class Slot(TypedDict):
    weekday: int
    opens_at: time
    closes_at: time


@transaction.atomic
def set_business_hours(*, merchant: Merchant, slots: Iterable[Slot]) -> list[BusinessHours]:
    """Reemplaza el horario completo. No admite franjas invertidas ni solapadas."""
    ordered = sorted(slots, key=lambda slot: (slot["weekday"], slot["opens_at"]))
    if any(slot["opens_at"] >= slot["closes_at"] for slot in ordered):
        raise ValidationFailed("Cada franja debe abrir antes de cerrar.")
    for previous, current in pairwise(ordered):
        if (
            previous["weekday"] == current["weekday"]
            and current["opens_at"] < previous["closes_at"]
        ):
            raise ValidationFailed("Hay franjas horarias que se solapan.")

    merchant.hours.all().delete()
    return BusinessHours.objects.bulk_create(
        BusinessHours(merchant=merchant, **slot) for slot in ordered
    )
