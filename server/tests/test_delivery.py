from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.accounts.models import CourierProfile
from apps.common.exceptions import Conflict, Forbidden, NotFound, ValidationFailed
from apps.common.models import ApprovalStatus
from apps.delivery.models import CourierLocation
from apps.delivery.selectors import available_couriers_near, ready_orders_near
from apps.delivery.services import assign_courier, set_availability, update_location
from apps.orders.models import OrderStatusChange
from apps.orders.states import OrderStatus
from tests.factories import (
    BELLA_VISTA,
    CASCO_VIEJO,
    OBARRIO,
    CourierProfileFactory,
    MerchantFactory,
    make_order,
)

pytestmark = pytest.mark.django_db


# --- disponibilidad -----------------------------------------------------------------------


def test_courier_can_go_online_and_offline() -> None:
    courier = CourierProfileFactory(availability=CourierProfile.Availability.OFFLINE)

    online = set_availability(courier=courier, availability="available")
    assert online.availability == CourierProfile.Availability.AVAILABLE

    offline = set_availability(courier=courier, availability="offline")
    assert offline.availability == CourierProfile.Availability.OFFLINE


def test_availability_rejects_busy_value_and_busy_courier() -> None:
    courier = CourierProfileFactory()
    with pytest.raises(Conflict, match="Solo puedes"):
        set_availability(courier=courier, availability="busy")

    busy = CourierProfileFactory(availability=CourierProfile.Availability.BUSY)
    with pytest.raises(Conflict, match="pedido en curso"):
        set_availability(courier=busy, availability="offline")


def test_unapproved_courier_cannot_change_availability_or_location() -> None:
    pending = CourierProfileFactory(approval_status=ApprovalStatus.PENDING)

    with pytest.raises(Forbidden):
        set_availability(courier=pending, availability="available")
    with pytest.raises(Forbidden):
        update_location(courier=pending, latitude=8.97, longitude=-79.52)


# --- ubicación ----------------------------------------------------------------------------


def test_location_keeps_a_single_row_per_courier() -> None:
    courier = CourierProfileFactory()

    update_location(courier=courier, latitude=8.97, longitude=-79.52)
    update_location(courier=courier, latitude=8.98, longitude=-79.53)

    assert CourierLocation.objects.filter(courier=courier).count() == 1
    stored = CourierLocation.objects.get(courier=courier)
    assert stored.location.y == pytest.approx(8.98)
    assert stored.location.x == pytest.approx(-79.53)
    assert str(stored).startswith("Repartidor")


def test_location_rejects_invalid_coordinates() -> None:
    with pytest.raises(ValidationFailed):
        update_location(courier=CourierProfileFactory(), latitude=120, longitude=0)


# --- asignación ---------------------------------------------------------------------------


def test_assign_courier_marks_both_sides_and_logs_event() -> None:
    order = make_order(OrderStatus.READY)
    courier = CourierProfileFactory()

    assigned = assign_courier(order_id=order.id, courier=courier)

    assert assigned.courier == courier
    courier.refresh_from_db()
    assert courier.availability == CourierProfile.Availability.BUSY
    event = OrderStatusChange.objects.get(order=order)
    assert (event.from_status, event.to_status, event.actor) == ("ready", "ready", courier.user)


def test_second_courier_cannot_take_an_already_assigned_order() -> None:
    order = make_order(OrderStatus.READY)
    first, second = CourierProfileFactory(), CourierProfileFactory()
    assign_courier(order_id=order.id, courier=first)

    with pytest.raises(Conflict, match="Otro repartidor"):
        assign_courier(order_id=order.id, courier=second)

    order.refresh_from_db()
    second.refresh_from_db()
    assert order.courier == first
    assert second.availability == CourierProfile.Availability.AVAILABLE


@pytest.mark.parametrize(
    "status", [OrderStatus.PENDING, OrderStatus.PREPARING, OrderStatus.DELIVERED]
)
def test_only_ready_orders_can_be_assigned(status: str) -> None:
    order = make_order(status)

    with pytest.raises(Conflict, match="no está listo"):
        assign_courier(order_id=order.id, courier=CourierProfileFactory())


def test_courier_must_be_available_and_approved() -> None:
    order = make_order(OrderStatus.READY)

    with pytest.raises(Conflict, match="Disponible"):
        assign_courier(
            order_id=order.id,
            courier=CourierProfileFactory(availability=CourierProfile.Availability.OFFLINE),
        )
    with pytest.raises(Forbidden):
        assign_courier(
            order_id=order.id,
            courier=CourierProfileFactory(approval_status=ApprovalStatus.SUSPENDED),
        )


def test_assign_unknown_order() -> None:
    with pytest.raises(NotFound):
        assign_courier(order_id=999_999, courier=CourierProfileFactory())


# --- consultas geoespaciales --------------------------------------------------------------


def test_ready_orders_near_are_sorted_by_distance_and_filtered_by_radius() -> None:
    courier = CourierProfileFactory()
    update_location(courier=courier, latitude=BELLA_VISTA.y, longitude=BELLA_VISTA.x)
    near = make_order(OrderStatus.READY, merchant=MerchantFactory(location=OBARRIO))  # ~1.5 km
    mid = make_order(OrderStatus.READY, merchant=MerchantFactory(location=CASCO_VIEJO))  # ~3.5 km
    far = make_order(
        OrderStatus.READY, merchant=MerchantFactory(location=Point(-79.9, 9.36, srid=4326))
    )
    make_order(OrderStatus.PREPARING, merchant=MerchantFactory(location=OBARRIO))  # no listo
    taken = make_order(OrderStatus.READY, merchant=MerchantFactory(location=OBARRIO))
    assign_courier(order_id=taken.id, courier=CourierProfileFactory())  # ya tiene repartidor

    result = list(ready_orders_near(courier=courier, radius_m=5000))

    assert result == [near, mid]
    assert far not in result
    assert result[0].distance.m < result[1].distance.m


def test_ready_orders_near_is_empty_without_courier_location() -> None:
    make_order(OrderStatus.READY)

    assert not ready_orders_near(courier=CourierProfileFactory()).exists()


def test_available_couriers_near_filters_status_distance_and_freshness() -> None:
    close = CourierProfileFactory()
    update_location(courier=close, latitude=OBARRIO.y, longitude=OBARRIO.x)
    farther = CourierProfileFactory()
    update_location(courier=farther, latitude=BELLA_VISTA.y, longitude=BELLA_VISTA.x)
    stale = CourierProfileFactory()
    update_location(courier=stale, latitude=OBARRIO.y, longitude=OBARRIO.x)
    CourierLocation.objects.filter(courier=stale).update(
        updated_at=timezone.now() - timedelta(minutes=30)
    )
    busy = CourierProfileFactory(availability=CourierProfile.Availability.BUSY)
    update_location(courier=busy, latitude=OBARRIO.y, longitude=OBARRIO.x)
    remote = CourierProfileFactory()
    update_location(courier=remote, latitude=9.36, longitude=-79.9)

    result = list(available_couriers_near(point=OBARRIO, radius_m=3000))

    assert result == [close, farther]
