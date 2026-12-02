import pytest

from apps.accounts.models import CourierProfile, Role, User
from apps.common.exceptions import (
    Conflict,
    Forbidden,
    InvalidTransition,
    NotFound,
    ValidationFailed,
)
from apps.delivery.services import assign_courier
from apps.orders.models import Order
from apps.orders.selectors import orders_for_user
from apps.orders.services import transition_order
from apps.orders.states import TRANSITIONS, OrderStatus
from tests.factories import CourierProfileFactory, MerchantFactory, UserFactory, make_order

pytestmark = pytest.mark.django_db


def advance(order: Order, to_status: str, actor: User) -> Order:
    return transition_order(order_id=order.id, to_status=to_status, actor=actor)


def test_full_happy_path_with_history_and_courier_release() -> None:
    order = make_order()
    merchant_user = order.merchant.owner
    courier = CourierProfileFactory()

    advance(order, OrderStatus.ACCEPTED, merchant_user)
    advance(order, OrderStatus.PREPARING, merchant_user)
    advance(order, OrderStatus.READY, merchant_user)
    assign_courier(order_id=order.id, courier=courier)
    advance(order, OrderStatus.ON_THE_WAY, courier.user)
    delivered = advance(order, OrderStatus.DELIVERED, courier.user)

    assert delivered.status == OrderStatus.DELIVERED
    courier.refresh_from_db()
    assert courier.availability == CourierProfile.Availability.AVAILABLE
    trail = [(c.from_status, c.to_status) for c in order.history.all()]
    assert trail == [
        ("pending", "accepted"),
        ("accepted", "preparing"),
        ("preparing", "ready"),
        ("ready", "ready"),  # asignación del repartidor
        ("ready", "on_the_way"),
        ("on_the_way", "delivered"),
    ]


def test_unknown_order_and_unknown_status() -> None:
    with pytest.raises(NotFound):
        transition_order(order_id=999_999, to_status="accepted", actor=UserFactory())

    order = make_order()
    with pytest.raises(ValidationFailed, match="no existe"):
        transition_order(order_id=order.id, to_status="teleported", actor=order.merchant.owner)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (OrderStatus.PENDING, OrderStatus.READY),  # saltar pasos
        (OrderStatus.ACCEPTED, OrderStatus.PENDING),  # retroceder
        (OrderStatus.DELIVERED, OrderStatus.CANCELLED),  # estado final
        (OrderStatus.CANCELLED, OrderStatus.ACCEPTED),  # estado final
        (OrderStatus.ON_THE_WAY, OrderStatus.CANCELLED),  # ya en camino no se cancela
    ],
)
def test_invalid_transitions_are_rejected(current: str, target: str) -> None:
    order = make_order(current)
    admin = UserFactory(role=Role.ADMIN)

    with pytest.raises(InvalidTransition):
        advance(order, target, admin)
    order.refresh_from_db()
    assert order.status == current


def test_every_declared_transition_is_reachable_by_admin() -> None:
    admin = UserFactory(role=Role.ADMIN)
    for current, targets in TRANSITIONS.items():
        for target in targets:
            order = make_order(current)
            if target == OrderStatus.ON_THE_WAY:
                order.courier = CourierProfileFactory()
                order.save()
            assert advance(order, target, admin).status == target


def test_role_must_be_allowed_for_the_transition() -> None:
    order = make_order()

    with pytest.raises(Forbidden):  # el cliente no puede aceptar su propio pedido
        advance(order, OrderStatus.ACCEPTED, order.customer)
    with pytest.raises(Forbidden):  # el repartidor tampoco
        advance(order, OrderStatus.ACCEPTED, CourierProfileFactory().user)


def test_merchant_must_own_the_order() -> None:
    order = make_order()
    other_merchant_user = MerchantFactory().owner

    with pytest.raises(Forbidden, match="no te pertenece"):
        advance(order, OrderStatus.ACCEPTED, other_merchant_user)


def test_customer_can_cancel_only_while_pending_and_only_own_order() -> None:
    order = make_order()
    with pytest.raises(Forbidden):
        advance(order, OrderStatus.CANCELLED, UserFactory())  # cliente ajeno
    assert advance(order, OrderStatus.CANCELLED, order.customer).status == OrderStatus.CANCELLED

    accepted = make_order(OrderStatus.ACCEPTED)
    with pytest.raises(Forbidden):  # ya aceptado: solo el comercio puede cancelar
        advance(accepted, OrderStatus.CANCELLED, accepted.customer)
    assert (
        advance(accepted, OrderStatus.CANCELLED, accepted.merchant.owner).status
        == OrderStatus.CANCELLED
    )


def test_only_the_assigned_courier_can_pick_up_and_deliver() -> None:
    order = make_order(OrderStatus.READY)
    assigned, other = CourierProfileFactory(), CourierProfileFactory()
    assign_courier(order_id=order.id, courier=assigned)

    with pytest.raises(Forbidden):
        advance(order, OrderStatus.ON_THE_WAY, other.user)
    advance(order, OrderStatus.ON_THE_WAY, assigned.user)
    with pytest.raises(Forbidden):
        advance(order, OrderStatus.DELIVERED, other.user)


def test_pickup_requires_an_assigned_courier() -> None:
    order = make_order(OrderStatus.READY)

    with pytest.raises(Conflict, match="repartidor asignado"):
        advance(order, OrderStatus.ON_THE_WAY, UserFactory(role=Role.ADMIN))


def test_cancelling_a_ready_order_releases_the_courier() -> None:
    order = make_order(OrderStatus.READY)
    courier = CourierProfileFactory()
    assign_courier(order_id=order.id, courier=courier)
    courier.refresh_from_db()
    assert courier.availability == CourierProfile.Availability.BUSY

    advance(order, OrderStatus.CANCELLED, order.merchant.owner)

    courier.refresh_from_db()
    assert courier.availability == CourierProfile.Availability.AVAILABLE


def test_transition_note_is_stored_in_history() -> None:
    order = make_order()

    transition_order(
        order_id=order.id,
        to_status=OrderStatus.CANCELLED,
        actor=order.merchant.owner,
        note="Sin stock",
    )

    assert order.history.get().note == "Sin stock"


def test_orders_for_user_is_scoped_by_role() -> None:
    order = make_order()
    other = make_order()
    courier = CourierProfileFactory()
    order.courier = courier
    order.save()
    admin = UserFactory(role=Role.ADMIN)

    assert list(orders_for_user(order.customer)) == [order]
    assert list(orders_for_user(order.merchant.owner)) == [order]
    assert list(orders_for_user(courier.user)) == [order]
    assert set(orders_for_user(admin)) == {order, other}
    assert str(order) == f"Pedido #{order.id} (pending)"
