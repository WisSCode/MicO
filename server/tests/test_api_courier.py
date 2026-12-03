import pytest

from apps.accounts.models import CourierProfile, Role
from apps.common.models import ApprovalStatus
from apps.orders.states import OrderStatus
from tests.factories import CourierProfileFactory, UserFactory, make_order

pytestmark = pytest.mark.django_db

HERE = {"latitude": 8.9893, "longitude": -79.5222}  # Obarrio


def test_pending_courier_can_only_see_the_profile(client_for):
    courier = CourierProfileFactory(approval_status=ApprovalStatus.PENDING)
    client = client_for(courier.user)
    order = make_order(OrderStatus.READY)

    assert client.get("/api/v1/courier/profile/").json()["approval_status"] == "pending"
    assert client.put("/api/v1/courier/location/", HERE).status_code == 403
    assert (
        client.put("/api/v1/courier/availability/", {"availability": "available"}).status_code
        == 403
    )
    assert client.get("/api/v1/courier/available-orders/").status_code == 403
    assert client.post(f"/api/v1/courier/orders/{order.pk}/claim/").status_code == 403


def test_courier_cannot_approve_itself_or_set_busy(client_for):
    courier = CourierProfileFactory(approval_status=ApprovalStatus.PENDING)
    client = client_for(courier.user)

    client.patch("/api/v1/courier/profile/", {"approval_status": "approved", "vehicle_type": "car"})
    courier.refresh_from_db()
    assert (courier.approval_status, courier.vehicle_type) == ("pending", "car")

    courier.approval_status = ApprovalStatus.APPROVED
    courier.save()
    approved = client_for(CourierProfile.objects.get(pk=courier.pk).user)
    response = approved.put("/api/v1/courier/availability/", {"availability": "busy"})
    assert response.status_code == 400


def test_delivery_flow(client_for):
    courier = CourierProfileFactory(availability=CourierProfile.Availability.OFFLINE)
    order = make_order(OrderStatus.READY)
    client = client_for(courier.user)

    online = client.put("/api/v1/courier/availability/", {"availability": "available"})
    assert online.json()["availability"] == "available"
    assert client.put("/api/v1/courier/location/", HERE).status_code == 204

    available = client.get("/api/v1/courier/available-orders/").json()["results"]
    assert [o["id"] for o in available] == [order.pk]
    assert not {"customer_name", "customer_phone", "delivery_address"} & set(available[0])

    claimed = client.post(f"/api/v1/courier/orders/{order.pk}/claim/")
    assert claimed.json()["allowed_actions"] == ["pick-up"]
    assert client.post(f"/api/v1/orders/{order.pk}/pick-up/").status_code == 200
    delivered = client.post(f"/api/v1/orders/{order.pk}/deliver/")
    assert delivered.json()["status"] == "delivered"


def test_unassigned_courier_cannot_act_on_the_order(client_for):
    assigned = CourierProfileFactory()
    order = make_order(OrderStatus.READY, courier=assigned)
    other = client_for(CourierProfileFactory().user)

    assert other.get(f"/api/v1/orders/{order.pk}/").status_code == 404
    assert other.post(f"/api/v1/orders/{order.pk}/pick-up/").status_code == 404
    assert other.post(f"/api/v1/courier/orders/{order.pk}/claim/").status_code == 409


@pytest.mark.parametrize("role", [Role.CUSTOMER, Role.MERCHANT])
def test_courier_area_denies_other_roles(client_for, role):
    client = client_for(UserFactory(role=role))

    assert client.get("/api/v1/courier/profile/").status_code == 403
    assert client.get("/api/v1/courier/available-orders/").status_code == 403
    assert client_for().get("/api/v1/courier/profile/").status_code == 401


def test_radius_is_bounded(client_for):
    client = client_for(CourierProfileFactory().user)

    response = client.get("/api/v1/courier/available-orders/", {"radius_m": 999999})

    assert response.status_code == 400
