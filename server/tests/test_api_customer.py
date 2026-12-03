import pytest

from apps.accounts.models import Role
from apps.addresses.models import Address
from apps.common.models import ApprovalStatus
from apps.orders.models import Order
from apps.orders.states import OrderStatus
from tests.factories import (
    AddressFactory,
    MerchantFactory,
    ProductFactory,
    UserFactory,
    make_order,
)

pytestmark = pytest.mark.django_db

# Bella Vista (dentro de la cobertura de Obarrio) y Colón (fuera)
NEAR = {"lat": 8.9770, "lng": -79.5290}
FAR = {"lat": 9.3600, "lng": -79.9000}
LOCATION = {"latitude": 8.9770, "longitude": -79.5290}


def test_public_catalog_hides_unapproved_and_filters(client_for):
    shown = MerchantFactory(name="Pizzería")
    hidden = MerchantFactory(approval_status=ApprovalStatus.PENDING)
    ProductFactory(merchant=shown, name="Pizza margarita")
    ProductFactory(merchant=shown, name="Agotado", is_available=False)
    ProductFactory(merchant=hidden, name="Pizza secreta")
    client = client_for()

    listing = client.get("/api/v1/merchants/", {"search": "pizz"}).json()
    products = client.get("/api/v1/products/", {"search": "pizza"}).json()
    menu = client.get(f"/api/v1/merchants/{shown.slug}/products/").json()

    assert [m["slug"] for m in listing["results"]] == [shown.slug]
    assert listing["results"][0]["accepting_orders"] is True
    assert [p["name"] for p in products["results"]] == ["Pizza margarita"]
    assert menu["count"] == 1
    assert client.get(f"/api/v1/merchants/{hidden.slug}/").status_code == 404
    assert client.get(f"/api/v1/merchants/{hidden.slug}/products/").status_code == 404


def test_merchants_filtered_by_delivery_coverage(client_for):
    MerchantFactory()
    client = client_for()

    assert client.get("/api/v1/merchants/", NEAR).json()["count"] == 1
    assert client.get("/api/v1/merchants/", FAR).json()["count"] == 0
    assert client.get("/api/v1/merchants/", {"lat": 8.9}).status_code == 400


def test_page_size_is_capped(client_for):
    ProductFactory.create_batch(3)

    body = client_for().get("/api/v1/products/", {"page_size": 2}).json()

    assert (body["count"], len(body["results"])) == (3, 2)
    assert body["next"]


def test_address_crud(client_for):
    client = client_for(UserFactory())

    first = client.post(
        "/api/v1/addresses/", {"label": "Casa", "line": "Calle 1", "location": LOCATION}
    )
    second = client.post(
        "/api/v1/addresses/", {"label": "Oficina", "line": "Calle 2", "location": LOCATION}
    )
    assert (first.status_code, first.json()["is_default"]) == (201, True)

    url = f"/api/v1/addresses/{second.json()['id']}/"
    assert client.patch(url, {"label": "Trabajo"}).json()["label"] == "Trabajo"
    assert client.post(f"{url}set-default/").json()["is_default"] is True
    assert client.delete(url).status_code == 204
    assert Address.objects.get().is_default


def test_foreign_address_is_invisible(client_for):
    address = AddressFactory()
    client = client_for(UserFactory())
    url = f"/api/v1/addresses/{address.pk}/"

    assert client.get("/api/v1/addresses/").json()["count"] == 0
    assert client.get(url).status_code == 404
    assert client.patch(url, {"label": "x"}).status_code == 404
    assert client.delete(url).status_code == 404
    assert client.post(f"{url}set-default/").status_code == 404


@pytest.mark.parametrize("url", ["/api/v1/addresses/", "/api/v1/cart/"])
@pytest.mark.parametrize("role", [Role.MERCHANT, Role.COURIER])
def test_customer_area_denies_other_roles(client_for, url, role):
    assert client_for(UserFactory(role=role)).get(url).status_code == 403
    assert client_for().get(url).status_code == 401


def test_cart_and_checkout_flow(client_for):
    customer = UserFactory()
    address = AddressFactory(user=customer)
    product = ProductFactory()
    client = client_for(customer)

    added = client.post("/api/v1/cart/items/", {"product_id": product.pk, "quantity": 2})
    assert added.status_code == 201
    assert added.json()["subtotal"] == "10.00"

    item_url = f"/api/v1/cart/items/{added.json()['items'][0]['id']}/"
    assert client.patch(item_url, {"quantity": 3}).json()["subtotal"] == "15.00"
    assert client_for(UserFactory()).delete(item_url).status_code == 404

    response = client.post(
        "/api/v1/checkout/",
        {
            "address_id": address.pk,
            "payment_method": "cash",
            "notes_by_merchant": {str(product.merchant_id): "Sin cebolla"},
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["total"] == "16.00"
    assert body["orders"][0]["notes"] == "Sin cebolla"
    assert body["orders"][0]["allowed_actions"] == ["cancel"]
    assert client.get("/api/v1/cart/").json()["items"] == []


def test_cart_can_be_emptied(client_for):
    client = client_for(UserFactory())
    added = client.post("/api/v1/cart/items/", {"product_id": ProductFactory().pk})
    item_url = f"/api/v1/cart/items/{added.json()['items'][0]['id']}/"

    assert client.delete(item_url).json()["items"] == []
    assert client.delete("/api/v1/cart/").status_code == 200


def test_checkout_cannot_use_a_foreign_address(client_for):
    customer = UserFactory()
    client = client_for(customer)
    client.post("/api/v1/cart/items/", {"product_id": ProductFactory().pk})

    response = client.post(
        "/api/v1/checkout/", {"address_id": AddressFactory().pk, "payment_method": "cash"}
    )

    assert response.status_code == 404
    assert not Order.objects.exists()


def test_orders_are_scoped_and_filtered(client_for):
    customer = UserFactory()
    active = make_order(customer=customer)
    done = make_order(OrderStatus.DELIVERED, customer=customer)
    foreign = make_order()
    client = client_for(customer)

    def ids(**params: str) -> list[int]:
        return [o["id"] for o in client.get("/api/v1/orders/", params).json()["results"]]

    assert sorted(ids()) == [active.pk, done.pk]
    assert ids(active="true") == [active.pk]
    assert ids(status="delivered") == [done.pk]
    assert client.get(f"/api/v1/orders/{foreign.pk}/").status_code == 404
    assert client.post(f"/api/v1/orders/{foreign.pk}/cancel/").status_code == 404


def test_customer_can_cancel_only_while_pending(client_for):
    customer = UserFactory()
    order = make_order(customer=customer)
    accepted = make_order(OrderStatus.ACCEPTED, customer=customer)
    client = client_for(customer)

    cancelled = client.post(f"/api/v1/orders/{order.pk}/cancel/", {"note": "Me equivoqué"})

    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["history"][-1]["note"] == "Me equivoqué"
    assert client.post(f"/api/v1/orders/{accepted.pk}/cancel/").status_code == 403
    assert client.post(f"/api/v1/orders/{accepted.pk}/accept/").status_code == 409


def test_orders_have_no_free_update(client_for):
    customer = UserFactory()
    order = make_order(customer=customer)
    client = client_for(customer)

    response = client.patch(f"/api/v1/orders/{order.pk}/", {"status": "delivered"})

    assert response.status_code == 405
    assert client.delete(f"/api/v1/orders/{order.pk}/").status_code == 405
