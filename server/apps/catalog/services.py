"""Reglas de selección y precio de productos con opciones."""

from collections import Counter
from collections.abc import Iterable
from decimal import Decimal

from apps.catalog.models import Option, Product
from apps.common.exceptions import ValidationFailed


def validate_selection(product: Product, option_ids: Iterable[int]) -> list[Option]:
    """Comprueba que las opciones elegidas son válidas para el producto y devuelve los objetos.

    Reglas: sin repetidos, todas pertenecen al producto y están disponibles, y cada grupo
    respeta su mínimo y máximo de selección.
    """
    ids = list(option_ids)
    if len(ids) != len(set(ids)):
        raise ValidationFailed("No se puede elegir la misma opción dos veces.")

    options = list(
        Option.objects.filter(id__in=ids, group__product=product).select_related("group")
    )
    if len(options) != len(ids):
        raise ValidationFailed("Alguna opción no pertenece a este producto.")
    if any(not option.is_available for option in options):
        raise ValidationFailed("Alguna opción elegida ya no está disponible.")

    chosen_per_group = Counter(option.group_id for option in options)
    for group in product.option_groups.all():
        count = chosen_per_group.get(group.id, 0)
        if count < group.min_select:
            raise ValidationFailed(f"Debes elegir al menos {group.min_select} en «{group.name}».")
        if count > group.max_select:
            raise ValidationFailed(
                f"Puedes elegir como máximo {group.max_select} en «{group.name}»."
            )
    return options


def unit_price(product: Product, options: Iterable[Option]) -> Decimal:
    """Precio unitario = precio base + recargos de las opciones (siempre desde la base de datos)."""
    return product.price + sum((option.price_delta for option in options), Decimal("0"))
