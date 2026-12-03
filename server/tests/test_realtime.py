"""WebSocket: autenticación, destinatarios de cada evento y envío de ubicación."""

import pytest
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from rest_framework.test import APIClient

from apps.accounts.services import issue_tokens
from apps.accounts.sessions import revoke_session
from apps.delivery.models import CourierLocation
from apps.delivery.services import assign_courier, update_location
from apps.orders.services import transition_order
from apps.orders.states import OrderStatus
from apps.realtime.tickets import issue_ticket, redeem_ticket
from config.asgi import application
from tests.factories import CourierProfileFactory, UserFactory, make_order

pytestmark = pytest.mark.django_db(transaction=True)

ORIGIN = [(b"origin", b"http://localhost:5173")]
HERE = {"latitude": 8.9893, "longitude": -79.5222}
db = database_sync_to_async


def socket(user, *, session: str = "s1", ticket: str | None = None, origin=ORIGIN):
    ticket = ticket or issue_ticket(user_id=user.pk, session_id=session)
    return WebsocketCommunicator(application, f"/ws/events/?ticket={ticket}", headers=origin)


async def connected(user, **kwargs) -> WebsocketCommunicator:
    communicator = socket(user, **kwargs)
    assert (await communicator.connect())[0]
    return communicator


def test_ticket_endpoint_requires_session_and_is_single_use():
    user = UserFactory()
    client = APIClient()
    assert client.post("/api/v1/realtime/ticket/").status_code == 401
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {issue_tokens(user)[0]}")

    ticket = client.post("/api/v1/realtime/ticket/").json()["ticket"]

    assert redeem_ticket(ticket)["user_id"] == user.pk
    assert redeem_ticket(ticket) is None


def test_connection_is_rejected_without_valid_ticket_or_origin():
    user = UserFactory()

    async def scenario() -> None:
        assert not (await socket(user, ticket="inventado").connect())[0]
        foreign = [(b"origin", b"https://evil.example")]
        assert not (await socket(user, origin=foreign).connect())[0]

    async_to_sync(scenario)()


def test_order_events_reach_only_the_participants():
    order = make_order()
    stranger = UserFactory()

    async def scenario() -> None:
        customer = await connected(order.customer)
        merchant = await connected(order.merchant.owner)
        other = await connected(stranger)

        await db(transition_order)(
            order_id=order.pk, to_status=OrderStatus.ACCEPTED, actor=order.merchant.owner
        )

        expected = {"type": "order.updated", "order_id": order.pk, "status": "accepted"}
        assert await customer.receive_json_from() == expected
        assert await merchant.receive_json_from() == expected
        assert await other.receive_nothing()
        for communicator in (customer, merchant, other):
            await communicator.disconnect()

    async_to_sync(scenario)()


def test_ready_orders_are_announced_to_nearby_couriers():
    courier = CourierProfileFactory()
    update_location(courier=courier, **HERE)
    order = make_order(OrderStatus.PREPARING)

    async def scenario() -> None:
        listener = await connected(courier.user)
        await db(transition_order)(
            order_id=order.pk, to_status=OrderStatus.READY, actor=order.merchant.owner
        )
        assert await listener.receive_json_from() == {
            "type": "order.available",
            "order_id": order.pk,
        }
        await listener.disconnect()

    async_to_sync(scenario)()


def test_courier_location_follows_the_order_stage():
    courier = CourierProfileFactory()
    order = make_order(OrderStatus.READY)
    assign_courier(order_id=order.pk, courier=courier)

    async def scenario() -> None:
        customer = await connected(order.customer)
        merchant = await connected(order.merchant.owner)
        driver = await connected(courier.user)

        await driver.send_json_to({"type": "location.update", **HERE})
        event = await merchant.receive_json_from()
        assert (event["type"], event["location"]) == ("courier.location", HERE)
        assert await customer.receive_nothing()  # aún no va en camino

        await db(transition_order)(
            order_id=order.pk, to_status=OrderStatus.ON_THE_WAY, actor=courier.user
        )
        assert (await customer.receive_json_from())["type"] == "order.updated"
        await db(update_location)(courier=courier, **HERE)
        assert (await customer.receive_json_from())["type"] == "courier.location"

        for communicator in (customer, merchant, driver):
            await communicator.disconnect()

    async_to_sync(scenario)()


def test_location_messages_are_validated():
    courier = CourierProfileFactory()
    customer = UserFactory()

    async def scenario() -> None:
        driver = await connected(courier.user)
        await driver.send_to(text_data="esto no es json")
        assert (await driver.receive_json_from())["type"] == "error"
        await driver.send_json_to({"type": "otra.cosa"})
        assert (await driver.receive_json_from())["type"] == "error"
        await driver.send_json_to({"type": "location.update", "latitude": 999, "longitude": 0})
        assert (await driver.receive_json_from())["type"] == "error"

        intruder = await connected(customer)
        await intruder.send_json_to({"type": "location.update", **HERE})
        assert "repartidores" in (await intruder.receive_json_from())["detail"]
        await driver.disconnect()
        await intruder.disconnect()

    async_to_sync(scenario)()
    assert not CourierLocation.objects.exists()


def test_logout_stops_events():
    order = make_order()

    async def scenario() -> None:
        customer = await connected(order.customer, session="cerrada")
        await db(revoke_session)("cerrada")
        await db(transition_order)(
            order_id=order.pk, to_status=OrderStatus.ACCEPTED, actor=order.merchant.owner
        )
        assert await customer.receive_output() == {"type": "websocket.close", "code": 4401}

    async_to_sync(scenario)()


def test_publish_failure_does_not_break_the_operation(monkeypatch):
    order = make_order()

    def broken() -> None:
        raise ConnectionError

    monkeypatch.setattr("apps.realtime.events.get_channel_layer", broken)

    transition_order(order_id=order.pk, to_status=OrderStatus.ACCEPTED, actor=order.merchant.owner)

    order.refresh_from_db()
    assert order.status == OrderStatus.ACCEPTED
