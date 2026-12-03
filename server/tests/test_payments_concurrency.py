"""Operaciones simultáneas sobre una misma compra (dos conexiones reales a la base)."""

import time
from collections.abc import Callable
from threading import Thread

import pytest
from django.db import connection

from apps.orders import services
from apps.orders.models import Checkout, Order, OrderStatusChange
from apps.orders.states import OrderStatus
from apps.payments.models import Payment
from tests.factories import CourierProfileFactory, MerchantFactory, UserFactory, make_order

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def slow_history(monkeypatch):
    """Alarga cada cambio de estado para que las dos transacciones se solapen."""
    create = OrderStatusChange.objects.create

    def slow(**kwargs):
        time.sleep(0.4)
        return create(**kwargs)

    monkeypatch.setattr(OrderStatusChange.objects, "create", slow)


def run_together(*calls: Callable[[], object], delay: float = 0.0) -> list[BaseException]:
    errors: list[BaseException] = []

    def runner(call: Callable[[], object]) -> None:
        try:
            call()
        except BaseException as exc:
            errors.append(exc)
        finally:
            connection.close()

    threads = [Thread(target=runner, args=(call,)) for call in calls]
    for thread in threads:
        thread.start()
        time.sleep(delay)
    for thread in threads:
        thread.join(timeout=15)
    return errors


def two_orders(method: str, status: str) -> tuple[Checkout, list[Order]]:
    customer = UserFactory()
    first = make_order(status, customer=customer, courier=CourierProfileFactory())
    second = make_order(
        status, customer=customer, courier=CourierProfileFactory(), merchant=MerchantFactory()
    )
    Order.objects.filter(pk=second.pk).update(checkout=first.checkout)
    Order.objects.filter(checkout=first.checkout).update(payment_method=method)
    return first.checkout, list(Order.objects.filter(checkout=first.checkout).order_by("pk"))


def test_simultaneous_deliveries_collect_the_cash(slow_history):
    checkout, _orders = two_orders("cash", OrderStatus.ON_THE_WAY)
    Payment.objects.create(checkout=checkout, provider="cash", amount=22)

    errors = run_together(
        *(
            lambda order=order: services.transition_order(
                order_id=order.pk, to_status=OrderStatus.DELIVERED, actor=order.courier.user
            )
            for order in Order.objects.select_related("courier__user").filter(checkout=checkout)
        )
    )

    assert errors == []
    assert Payment.objects.get().status == "succeeded"


@pytest.mark.parametrize("payment_first", [True, False])
def test_paying_while_an_order_is_cancelled_refunds_it(slow_history, payment_first):
    checkout, orders = two_orders("card", OrderStatus.PENDING)
    Payment.objects.create(checkout=checkout, provider="simulated", amount=22)
    customer = checkout.customer

    def pay() -> object:
        return services.settle_simulated_payment(
            customer=customer, checkout_id=checkout.pk, succeeded=True
        )

    def cancel() -> object:
        return services.transition_order(
            order_id=orders[0].pk, to_status=OrderStatus.CANCELLED, actor=customer
        )

    calls = (pay, cancel) if payment_first else (cancel, pay)
    errors = run_together(*calls, delay=0.1)

    payment = Payment.objects.get()
    assert errors == []
    assert (payment.status, payment.refunded_amount) == ("succeeded", orders[0].total)
