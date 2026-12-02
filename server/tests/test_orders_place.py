from datetime import datetime, time
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from apps.accounts.models import User
from apps.addresses.models import Address
from apps.cart.models import CartItem
from apps.cart.services import add_item
from apps.common.exceptions import NotFound, ValidationFailed
from apps.common.models import ApprovalStatus
from apps.merchants.models import BusinessHours
from apps.orders.models import Checkout, Order, OrderStatusChange
from apps.orders.services import place_order
from apps.orders.states import OrderStatus
from tests.factories import (
    COLON,
    AddressFactory,
    MerchantFactory,
    OptionFactory,
    OptionGroupFactory,
    ProductFactory,
    UserFactory,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def customer() -> User:
    return UserFactory(full_name="Ana Pérez", phone="6111-2222")


@pytest.fixture
def address(customer: User) -> Address:
    return AddressFactory(user=customer, label="Casa", reference="Edificio azul")


def test_place_order_creates_order_with_server_side_prices(
    customer: User, address: Address
) -> None:
    merchant = MerchantFactory(delivery_fee=Decimal("1.50"))
    product = ProductFactory(merchant=merchant, price=Decimal("8.00"))
    extra = OptionFactory(
        group=OptionGroupFactory(product=product), price_delta=Decimal("1.25"), name="Queso"
    )
    add_item(user=customer, product_id=product.id, quantity=2, option_ids=[extra.id])

    checkout = place_order(customer=customer, address_id=address.id, payment_method="cash")

    order = checkout.orders.get()
    assert order.subtotal == Decimal("18.50")  # (8.00 + 1.25) * 2
    assert order.delivery_fee == Decimal("1.50")
    assert order.total == Decimal("20.00")
    assert checkout.total == Decimal("20.00")
    assert order.status == OrderStatus.PENDING
    item = order.items.get()
    assert (item.product_name, item.unit_price, item.quantity) == (product.name, Decimal("9.25"), 2)
    assert item.line_total == Decimal("18.50")
    assert [(o.name, o.price_delta) for o in item.options.all()] == [("Queso", Decimal("1.25"))]


def test_order_keeps_a_snapshot_of_delivery_data_and_prices(
    customer: User, address: Address
) -> None:
    product = ProductFactory(price=Decimal("5.00"), name="Pizza")
    add_item(user=customer, product_id=product.id)
    order = place_order(
        customer=customer, address_id=address.id, payment_method="card"
    ).orders.get()

    product.price = Decimal("99.00")
    product.name = "Otra cosa"
    product.save()
    address.line = "Dirección nueva"
    address.save()
    order.refresh_from_db()

    assert order.items.get().unit_price == Decimal("5.00")
    assert order.items.get().product_name == "Pizza"
    assert order.delivery_address == "Calle 47, Bella Vista"
    assert (order.customer_name, order.customer_phone) == ("Ana Pérez", "6111-2222")
    assert (order.delivery_label, order.delivery_reference) == ("Casa", "Edificio azul")
    assert order.delivery_location.equals(address.location)


def test_place_order_splits_cart_by_merchant_and_clears_it(
    customer: User, address: Address
) -> None:
    first, second = (
        MerchantFactory(delivery_fee=Decimal("1.00")),
        MerchantFactory(delivery_fee=Decimal("2.00")),
    )
    add_item(user=customer, product_id=ProductFactory(merchant=first, price=Decimal("4.00")).id)
    add_item(user=customer, product_id=ProductFactory(merchant=second, price=Decimal("6.00")).id)

    checkout = place_order(
        customer=customer,
        address_id=address.id,
        payment_method="yappy",
        notes_by_merchant={first.id: "Sin picante"},
    )

    orders = {order.merchant_id: order for order in checkout.orders.all()}
    assert set(orders) == {first.id, second.id}
    assert orders[first.id].total == Decimal("5.00")
    assert orders[second.id].total == Decimal("8.00")
    assert orders[first.id].notes == "Sin picante"
    assert orders[second.id].notes == ""
    assert checkout.total == Decimal("13.00")
    assert not CartItem.objects.filter(cart__user=customer).exists()


def test_place_order_records_initial_history(customer: User, address: Address) -> None:
    add_item(user=customer, product_id=ProductFactory().id)

    order = place_order(
        customer=customer, address_id=address.id, payment_method="cash"
    ).orders.get()

    change = OrderStatusChange.objects.get(order=order)
    assert (change.from_status, change.to_status, change.actor) == ("", "pending", customer)


def test_empty_or_missing_cart_is_rejected(customer: User, address: Address) -> None:
    with pytest.raises(ValidationFailed, match="vacío"):
        place_order(customer=customer, address_id=address.id, payment_method="cash")

    item = add_item(user=customer, product_id=ProductFactory().id)
    item.delete()
    with pytest.raises(ValidationFailed, match="vacío"):
        place_order(customer=customer, address_id=address.id, payment_method="cash")


def test_cannot_use_someone_elses_address(customer: User) -> None:
    add_item(user=customer, product_id=ProductFactory().id)
    foreign = AddressFactory()

    with pytest.raises(NotFound):
        place_order(customer=customer, address_id=foreign.id, payment_method="cash")


def test_invalid_payment_method_is_rejected(customer: User, address: Address) -> None:
    add_item(user=customer, product_id=ProductFactory().id)

    with pytest.raises(ValidationFailed, match="pago"):
        place_order(customer=customer, address_id=address.id, payment_method="bitcoin")


def test_address_outside_delivery_radius_is_rejected(customer: User) -> None:
    far = AddressFactory(user=customer, location=COLON)
    add_item(user=customer, product_id=ProductFactory().id)

    with pytest.raises(ValidationFailed, match="no entrega"):
        place_order(customer=customer, address_id=far.id, payment_method="cash")


def test_delivery_radius_is_per_merchant(customer: User, address: Address) -> None:
    near_only = MerchantFactory(delivery_radius_m=500)  # Bella Vista está a ~1.5 km
    add_item(user=customer, product_id=ProductFactory(merchant=near_only).id)

    with pytest.raises(ValidationFailed, match="no entrega"):
        place_order(customer=customer, address_id=address.id, payment_method="cash")


@pytest.mark.parametrize(
    "merchant_kwargs",
    [{"is_open": False}, {"approval_status": ApprovalStatus.SUSPENDED}],
)
def test_closed_or_unapproved_merchant_is_rejected(
    customer: User, address: Address, merchant_kwargs: dict[str, object]
) -> None:
    merchant = MerchantFactory()
    add_item(user=customer, product_id=ProductFactory(merchant=merchant).id)
    for field, value in merchant_kwargs.items():
        setattr(merchant, field, value)
    merchant.save()

    with pytest.raises(ValidationFailed, match="no está recibiendo pedidos"):
        place_order(customer=customer, address_id=address.id, payment_method="cash")


def test_merchant_outside_business_hours_is_rejected(customer: User, address: Address) -> None:
    merchant = MerchantFactory()
    BusinessHours.objects.create(
        merchant=merchant, weekday=0, opens_at=time(9, 0), closes_at=time(18, 0)
    )
    add_item(user=customer, product_id=ProductFactory(merchant=merchant).id)
    monday_night = datetime(2025, 6, 2, 23, 0, tzinfo=ZoneInfo("America/Panama"))

    with (
        patch("apps.merchants.models.timezone.now", return_value=monday_night),
        pytest.raises(ValidationFailed, match="no está recibiendo pedidos"),
    ):
        place_order(customer=customer, address_id=address.id, payment_method="cash")


def test_product_becoming_unavailable_blocks_the_order(customer: User, address: Address) -> None:
    product = ProductFactory()
    add_item(user=customer, product_id=product.id)
    product.is_available = False
    product.save()

    with pytest.raises(ValidationFailed, match="ya no está disponible"):
        place_order(customer=customer, address_id=address.id, payment_method="cash")


def test_option_becoming_unavailable_blocks_the_order(customer: User, address: Address) -> None:
    product = ProductFactory()
    option = OptionFactory(group=OptionGroupFactory(product=product))
    add_item(user=customer, product_id=product.id, option_ids=[option.id])
    option.is_available = False
    option.save()

    with pytest.raises(ValidationFailed, match="ya no está disponible"):
        place_order(customer=customer, address_id=address.id, payment_method="cash")


def test_failure_in_one_merchant_rolls_back_everything(customer: User, address: Address) -> None:
    good = MerchantFactory()
    closed = MerchantFactory()
    add_item(user=customer, product_id=ProductFactory(merchant=good).id)
    add_item(user=customer, product_id=ProductFactory(merchant=closed).id)
    closed.is_open = False
    closed.save()

    with pytest.raises(ValidationFailed):
        place_order(customer=customer, address_id=address.id, payment_method="cash")

    assert not Checkout.objects.exists()
    assert not Order.objects.exists()
    assert CartItem.objects.filter(cart__user=customer).count() == 2  # el carrito queda intacto
