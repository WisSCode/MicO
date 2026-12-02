import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.models import User
from apps.addresses.models import Address
from apps.cart.services import add_item
from apps.catalog.models import Product
from apps.delivery.services import assign_courier, set_availability
from apps.merchants.models import Merchant
from apps.orders.services import place_order, transition_order
from apps.orders.states import OrderStatus

pytestmark = pytest.mark.django_db


def test_seed_refuses_to_run_without_debug(settings) -> None:  # type: ignore[no-untyped-def]
    settings.DEBUG = False

    with pytest.raises(CommandError, match="DEBUG"):
        call_command("seed_demo")


def test_seed_is_idempotent(settings) -> None:  # type: ignore[no-untyped-def]
    settings.DEBUG = True

    call_command("seed_demo")
    counts = (User.objects.count(), Merchant.objects.count(), Product.objects.count())
    call_command("seed_demo")

    assert (User.objects.count(), Merchant.objects.count(), Product.objects.count()) == counts
    assert counts == (5, 2, 6)


def test_seeded_data_supports_a_complete_order_flow(settings) -> None:  # type: ignore[no-untyped-def]
    """Prueba de integración: de los datos demo a un pedido entregado."""
    settings.DEBUG = True
    call_command("seed_demo")
    customer = User.objects.get(email="cliente@mico.test")
    courier_user = User.objects.get(email="repartidor@mico.test")
    pizza = Product.objects.get(name="Pepperoni")

    add_item(user=customer, product_id=pizza.id, quantity=2)
    address = Address.objects.get(user=customer)
    order = place_order(
        customer=customer, address_id=address.id, payment_method="cash"
    ).orders.get()

    owner = order.merchant.owner
    for status in (OrderStatus.ACCEPTED, OrderStatus.PREPARING, OrderStatus.READY):
        transition_order(order_id=order.id, to_status=status, actor=owner)
    courier = courier_user.courier_profile
    set_availability(courier=courier, availability="available")
    assign_courier(order_id=order.id, courier=courier)
    transition_order(order_id=order.id, to_status=OrderStatus.ON_THE_WAY, actor=courier_user)
    delivered = transition_order(
        order_id=order.id, to_status=OrderStatus.DELIVERED, actor=courier_user
    )

    assert delivered.status == OrderStatus.DELIVERED
    assert delivered.total == pizza.price * 2 + order.merchant.delivery_fee
