from datetime import timedelta
from io import BytesIO
from urllib.error import URLError

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.tasks import cleanup_accounts
from apps.delivery.services import update_location
from apps.orders.models import Order
from apps.orders.states import OrderStatus
from apps.orders.tasks import expire_pending_orders
from apps.payments.models import Payment
from apps.routes.services import get_route
from tests.factories import (
    BELLA_VISTA,
    OBARRIO,
    AddressFactory,
    CourierProfileFactory,
    MerchantFactory,
    ProductFactory,
    UserFactory,
    make_order,
)

pytestmark = pytest.mark.django_db


def age(model, pk: int, **delta: int) -> None:
    model.objects.filter(pk=pk).update(created_at=timezone.now() - timedelta(**delta))


def checkout(client_for, method: str = "card", merchants: int = 1):
    customer = UserFactory()
    client = client_for(customer)
    for _ in range(merchants):
        product = ProductFactory(merchant=MerchantFactory())
        client.post("/api/v1/cart/items/", {"product_id": product.pk})
    response = client.post(
        "/api/v1/checkout/",
        {"address_id": AddressFactory(user=customer).pk, "payment_method": method},
    )
    return client, response


def simulate(client, checkout_id: int, succeeded: bool):
    return client.post(f"/api/v1/payments/{checkout_id}/simulate/", {"succeeded": succeeded})


def act(client_for, order: Order, action: str):
    return client_for(order.merchant.owner).post(f"/api/v1/orders/{order.pk}/{action}/")


# --------------------------------------------------------------- tareas
def test_only_stale_pending_orders_expire():
    stale, fresh = make_order(), make_order()
    accepted = make_order(OrderStatus.ACCEPTED)
    for order in (stale, accepted):
        age(Order, order.pk, minutes=20)

    assert expire_pending_orders() == 1

    stale.refresh_from_db()
    fresh.refresh_from_db()
    assert (stale.status, fresh.status) == ("cancelled", "pending")
    assert stale.history.get().actor is None


def test_cleanup_removes_only_old_unconfirmed_accounts():
    old = UserFactory(email_pending=True)
    recent = UserFactory(email_pending=True)
    confirmed = UserFactory()
    age(User, old.pk, days=5)
    age(User, confirmed.pk, days=5)

    cleanup_accounts()

    assert set(User.objects.values_list("pk", flat=True)) == {recent.pk, confirmed.pk}


# --------------------------------------------------------------- pagos
def test_unpaid_order_cannot_be_accepted_until_payment_succeeds(client_for):
    client, response = checkout(client_for)
    order = Order.objects.get()
    assert response.json()["orders"][0]["payment_status"] == "pending"
    merchant_view = client_for(order.merchant.owner).get(f"/api/v1/orders/{order.pk}/")
    assert merchant_view.json()["allowed_actions"] == ["cancel"]
    assert act(client_for, order, "accept").status_code == 409

    paid = simulate(client, order.checkout_id, True)

    assert paid.json()["status"] == "succeeded"
    assert simulate(client, order.checkout_id, False).status_code == 409
    assert act(client_for, order, "accept").status_code == 200


def test_rejected_payment_cancels_the_orders(client_for):
    client, response = checkout(client_for, merchants=2)

    simulate(client, response.json()["id"], False)

    assert set(Order.objects.values_list("status", flat=True)) == {"cancelled"}
    assert Payment.objects.get().status == "failed"


def test_cancelling_paid_orders_refunds_each_part(client_for):
    client, response = checkout(client_for, merchants=2)
    checkout_id = response.json()["id"]
    simulate(client, checkout_id, True)
    first, second = Order.objects.order_by("pk")

    act(client_for, first, "cancel")
    partial = client.get(f"/api/v1/payments/{checkout_id}/").json()
    act(client_for, second, "cancel")
    full = client.get(f"/api/v1/payments/{checkout_id}/").json()

    assert (partial["status"], partial["refunded_amount"]) == ("succeeded", f"{first.total:.2f}")
    assert (full["status"], full["refunded_amount"]) == ("refunded", full["amount"])


def test_order_cancelled_before_paying_is_refunded_on_payment(client_for):
    client, response = checkout(client_for, merchants=2)
    first = Order.objects.order_by("pk").first()
    client.post(f"/api/v1/orders/{first.pk}/cancel/")

    paid = simulate(client, response.json()["id"], True)

    assert paid.json()["refunded_amount"] == f"{first.total:.2f}"


def test_cash_is_collected_on_delivery(client_for):
    checkout(client_for, method="cash")
    order = Order.objects.get()
    courier = CourierProfileFactory()
    for action in ("accept", "prepare", "ready"):
        act(client_for, order, action)
    driver = client_for(courier.user)
    driver.post(f"/api/v1/courier/orders/{order.pk}/claim/")
    driver.post(f"/api/v1/orders/{order.pk}/pick-up/")
    assert Payment.objects.get().status == "pending"

    driver.post(f"/api/v1/orders/{order.pk}/deliver/")

    assert Payment.objects.get().status == "succeeded"


def test_online_methods_are_unavailable_without_a_provider(client_for, settings):
    settings.PAYMENTS_SIMULATED = False

    _, response = checkout(client_for)

    assert response.status_code == 400
    assert not Order.objects.exists()


def test_payments_of_others_are_hidden(client_for):
    _, response = checkout(client_for)
    intruder = client_for(UserFactory())
    checkout_id = response.json()["id"]

    assert intruder.get(f"/api/v1/payments/{checkout_id}/").status_code == 404
    assert simulate(intruder, checkout_id, True).status_code == 404


# --------------------------------------------------------------- rutas
def test_route_and_location_respect_the_order_stage(client_for):
    courier = CourierProfileFactory()
    update_location(courier=courier, latitude=8.98, longitude=-79.52)
    order = make_order(OrderStatus.READY, courier=courier)
    customer = client_for(order.customer)
    merchant = client_for(order.merchant.owner)
    url = f"/api/v1/orders/{order.pk}/"

    assert customer.get(f"{url}courier-location/").status_code == 404
    assert merchant.get(f"{url}courier-location/").status_code == 200
    assert customer.get(f"{url}route/").json()["coordinates"][0] == [OBARRIO.x, OBARRIO.y]

    order.status = OrderStatus.ON_THE_WAY
    order.save()
    assert customer.get(f"{url}courier-location/").json()["location"]["latitude"] == 8.98
    route = customer.get(f"{url}route/").json()
    assert route["coordinates"] == [[-79.52, 8.98], [BELLA_VISTA.x, BELLA_VISTA.y]]
    assert route["estimated"] is True

    assert client_for(UserFactory()).get(f"{url}route/").status_code == 404
    order.status = OrderStatus.DELIVERED
    order.save()
    assert customer.get(f"{url}route/").status_code == 409
    assert customer.get(f"{url}courier-location/").status_code == 409


def test_route_uses_the_provider_and_caches_it(settings, monkeypatch):
    settings.ROUTING_URL = "http://router.example"
    urls: list[str] = []
    payload = (
        b'{"routes":[{"distance":1500.4,"duration":300,"geometry":{"coordinates":[[1,2],[3,4]]}}]}'
    )

    def fake(request, timeout):
        urls.append(request.full_url)
        return BytesIO(payload)

    monkeypatch.setattr("apps.routes.services.urlopen", fake)

    first = get_route(origin=OBARRIO, destination=BELLA_VISTA)
    second = get_route(origin=OBARRIO, destination=BELLA_VISTA)

    assert first == second
    assert (first.distance_m, first.estimated, len(urls)) == (1500, False, 1)
    assert urls[0].startswith("http://router.example/route/v1/driving/-79.52220,8.98930;")


def test_route_falls_back_when_the_provider_fails(settings, monkeypatch):
    settings.ROUTING_URL = "http://router.example"

    def broken(request, timeout):
        raise URLError("caído")

    monkeypatch.setattr("apps.routes.services.urlopen", broken)

    route = get_route(origin=OBARRIO, destination=BELLA_VISTA)

    assert route.estimated
    assert 1_000 < route.distance_m < 2_500
