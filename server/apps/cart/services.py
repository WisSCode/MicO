from collections.abc import Iterable

from django.conf import settings
from django.db import transaction

from apps.accounts.models import User
from apps.cart.models import Cart, CartItem
from apps.catalog.models import Product
from apps.catalog.services import validate_selection
from apps.common.exceptions import NotFound, ValidationFailed
from apps.common.models import ApprovalStatus


def get_or_create_cart(user: User) -> Cart:
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def _check_quantity(quantity: int) -> None:
    max_quantity: int = settings.CART_MAX_LINE_QUANTITY
    if not 1 <= quantity <= max_quantity:
        raise ValidationFailed(f"La cantidad debe estar entre 1 y {max_quantity}.")


@transaction.atomic
def add_item(
    *,
    user: User,
    product_id: int,
    quantity: int = 1,
    option_ids: Iterable[int] = (),
    notes: str = "",
) -> CartItem:
    """Agrega un producto; si ya hay una línea idéntica (opciones y notas) suma cantidad."""
    _check_quantity(quantity)
    try:
        product = Product.objects.select_related("merchant").get(pk=product_id)
    except Product.DoesNotExist as exc:
        raise NotFound("El producto no existe.") from exc
    if not product.is_available or product.merchant.approval_status != ApprovalStatus.APPROVED:
        raise ValidationFailed("El producto no está disponible.")

    options = validate_selection(product, option_ids)
    wanted = {option.id for option in options}
    cart = get_or_create_cart(user)

    for item in cart.items.filter(product=product, notes=notes).prefetch_related("options"):
        if {option.id for option in item.options.all()} == wanted:
            new_quantity = item.quantity + quantity
            _check_quantity(new_quantity)
            item.quantity = new_quantity
            item.save(update_fields=["quantity", "updated_at"])
            return item

    item = CartItem.objects.create(cart=cart, product=product, quantity=quantity, notes=notes)
    item.options.set(options)
    return item


def _get_item(user: User, item_id: int) -> CartItem:
    try:
        return CartItem.objects.get(pk=item_id, cart__user=user)
    except CartItem.DoesNotExist as exc:
        raise NotFound("El ítem no existe en tu carrito.") from exc


@transaction.atomic
def set_item_quantity(*, user: User, item_id: int, quantity: int) -> CartItem | None:
    """Cambia la cantidad de una línea. Con 0 la elimina y devuelve ``None``."""
    item = _get_item(user, item_id)
    if quantity == 0:
        item.delete()
        return None
    _check_quantity(quantity)
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])
    return item


def remove_item(*, user: User, item_id: int) -> None:
    _get_item(user, item_id).delete()


def clear_cart(*, user: User) -> None:
    CartItem.objects.filter(cart__user=user).delete()
