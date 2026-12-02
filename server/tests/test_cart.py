import pytest

from apps.cart.models import CartItem
from apps.cart.services import add_item, clear_cart, remove_item, set_item_quantity
from apps.common.exceptions import NotFound, ValidationFailed
from apps.common.models import ApprovalStatus
from tests.factories import (
    MerchantFactory,
    OptionFactory,
    OptionGroupFactory,
    ProductFactory,
    UserFactory,
)

pytestmark = pytest.mark.django_db


def test_add_item_creates_cart_and_line() -> None:
    user, product = UserFactory(), ProductFactory()

    item = add_item(user=user, product_id=product.id, quantity=2)

    assert item.quantity == 2
    assert item.cart.user == user


def test_adding_identical_line_merges_quantity() -> None:
    user, product = UserFactory(), ProductFactory()

    add_item(user=user, product_id=product.id, quantity=1)
    merged = add_item(user=user, product_id=product.id, quantity=2)

    assert merged.quantity == 3
    assert CartItem.objects.filter(cart__user=user).count() == 1


def test_different_options_or_notes_create_separate_lines() -> None:
    user, product = UserFactory(), ProductFactory()
    option = OptionFactory(group=OptionGroupFactory(product=product))

    add_item(user=user, product_id=product.id)
    add_item(user=user, product_id=product.id, option_ids=[option.id])
    add_item(user=user, product_id=product.id, notes="sin cebolla")

    assert CartItem.objects.filter(cart__user=user).count() == 3


def test_same_options_merge_into_existing_line() -> None:
    user, product = UserFactory(), ProductFactory()
    option = OptionFactory(group=OptionGroupFactory(product=product))

    add_item(user=user, product_id=product.id, option_ids=[option.id])
    merged = add_item(user=user, product_id=product.id, option_ids=[option.id])

    assert merged.quantity == 2


def test_invalid_options_are_rejected() -> None:
    user, product = UserFactory(), ProductFactory()

    with pytest.raises(ValidationFailed):
        add_item(user=user, product_id=product.id, option_ids=[OptionFactory().id])


def test_unknown_product_is_not_found() -> None:
    with pytest.raises(NotFound):
        add_item(user=UserFactory(), product_id=999_999)


def test_unavailable_product_or_unapproved_merchant_is_rejected() -> None:
    user = UserFactory()
    hidden = ProductFactory(is_available=False)
    pending = ProductFactory(merchant=MerchantFactory(approval_status=ApprovalStatus.PENDING))

    with pytest.raises(ValidationFailed):
        add_item(user=user, product_id=hidden.id)
    with pytest.raises(ValidationFailed):
        add_item(user=user, product_id=pending.id)


@pytest.mark.parametrize("quantity", [0, -1, 51])
def test_quantity_out_of_range_is_rejected(quantity: int) -> None:
    with pytest.raises(ValidationFailed):
        add_item(user=UserFactory(), product_id=ProductFactory().id, quantity=quantity)


def test_merging_cannot_exceed_maximum_quantity() -> None:
    user, product = UserFactory(), ProductFactory()
    add_item(user=user, product_id=product.id, quantity=50)

    with pytest.raises(ValidationFailed):
        add_item(user=user, product_id=product.id, quantity=1)


def test_set_quantity_updates_and_zero_removes() -> None:
    user = UserFactory()
    item = add_item(user=user, product_id=ProductFactory().id)

    updated = set_item_quantity(user=user, item_id=item.id, quantity=5)
    assert updated is not None
    assert updated.quantity == 5

    assert set_item_quantity(user=user, item_id=item.id, quantity=0) is None
    assert not CartItem.objects.filter(pk=item.pk).exists()


def test_set_quantity_validates_range() -> None:
    user = UserFactory()
    item = add_item(user=user, product_id=ProductFactory().id)

    with pytest.raises(ValidationFailed):
        set_item_quantity(user=user, item_id=item.id, quantity=99)


def test_user_cannot_touch_someone_elses_item() -> None:
    owner, intruder = UserFactory(), UserFactory()
    item = add_item(user=owner, product_id=ProductFactory().id)

    with pytest.raises(NotFound):
        set_item_quantity(user=intruder, item_id=item.id, quantity=3)
    with pytest.raises(NotFound):
        remove_item(user=intruder, item_id=item.id)
    assert CartItem.objects.filter(pk=item.pk).exists()


def test_remove_and_clear() -> None:
    user = UserFactory()
    first = add_item(user=user, product_id=ProductFactory().id)
    add_item(user=user, product_id=ProductFactory().id)

    remove_item(user=user, item_id=first.id)
    assert CartItem.objects.filter(cart__user=user).count() == 1

    clear_cart(user=user)
    assert not CartItem.objects.filter(cart__user=user).exists()
    assert str(user.cart) == f"Carrito de {user}"
