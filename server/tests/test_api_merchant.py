from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.accounts.models import Role
from apps.catalog.models import Product
from apps.common.models import ApprovalStatus
from apps.merchants.models import Merchant
from apps.orders.states import OrderStatus
from tests.factories import (
    CategoryFactory,
    MerchantFactory,
    OptionFactory,
    ProductFactory,
    UserFactory,
    make_order,
)

pytestmark = pytest.mark.django_db

STORE = {
    "name": "Mi Fonda",
    "address_line": "Vía España",
    "location": {"latitude": 8.98, "longitude": -79.52},
}


def png(name: str = "foto.png") -> SimpleUploadedFile:
    buffer = BytesIO()
    Image.new("RGB", (4, 4)).save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def test_new_store_is_pending_and_cannot_self_approve(client_for):
    owner = UserFactory(role=Role.MERCHANT)
    client = client_for(owner)

    created = client.post("/api/v1/merchant/stores/", STORE | {"approval_status": "approved"})
    url = f"/api/v1/merchant/stores/{created.json()['id']}/"
    updated = client.patch(url, {"is_open": True, "approval_status": "approved"})

    assert created.status_code == 201
    assert updated.json()["is_open"] is True
    store = Merchant.objects.get()
    assert (store.owner, store.approval_status) == (owner, ApprovalStatus.PENDING)
    assert client.delete(url).status_code == 405
    assert client.put(url, STORE).status_code == 405


def test_business_hours_are_replaced_and_validated(client_for):
    store = MerchantFactory()
    client = client_for(store.owner)
    url = f"/api/v1/merchant/stores/{store.pk}/hours/"
    slot = {"weekday": 0, "opens_at": "09:00", "closes_at": "17:00"}
    overlap = {"weekday": 0, "opens_at": "16:00", "closes_at": "20:00"}
    inverted = {"weekday": 1, "opens_at": "18:00", "closes_at": "09:00"}

    assert client.put(url, [slot]).status_code == 200
    assert client.put(url, [slot, overlap]).status_code == 400
    assert client.put(url, [inverted]).status_code == 400
    assert store.hours.count() == 1


def test_catalog_management(client_for):
    store = MerchantFactory()
    client = client_for(store.owner)

    category = client.post(
        "/api/v1/merchant/categories/", {"merchant": store.pk, "name": "Platos"}
    ).json()
    product = client.post(
        "/api/v1/merchant/products/",
        {"merchant": store.pk, "category": category["id"], "name": "Arroz", "price": "4.50"},
    ).json()
    group = client.post(
        "/api/v1/merchant/option-groups/",
        {"product": product["id"], "name": "Extras", "min_select": 0, "max_select": 1},
    ).json()
    option = client.post(
        "/api/v1/merchant/options/",
        {"group": group["id"], "name": "Huevo", "price_delta": "0.50"},
    )

    assert option.status_code == 201
    url = f"/api/v1/merchant/products/{product['id']}/"
    assert client.patch(url, {"price": "5.00"}).json()["price"] == "5.00"
    assert client.get(url).json()["option_groups"][0]["options"][0]["name"] == "Huevo"
    assert client.delete(url).status_code == 204


@pytest.mark.parametrize("payload", [{"price": "-1"}, {"price": "abc"}])
def test_invalid_product_is_rejected(client_for, payload):
    store = MerchantFactory()

    response = client_for(store.owner).post(
        "/api/v1/merchant/products/", {"merchant": store.pk, "name": "x"} | payload
    )

    assert response.status_code == 400
    assert response.json()["errors"]


def test_product_cannot_move_or_use_a_foreign_category(client_for):
    product = ProductFactory()
    owner = product.merchant.owner
    other_own_store = MerchantFactory(owner=owner)
    client = client_for(owner)
    url = f"/api/v1/merchant/products/{product.pk}/"

    assert client.patch(url, {"merchant": other_own_store.pk}).status_code == 400
    assert client.patch(url, {"category": CategoryFactory().pk}).status_code == 400
    own_but_other_store = CategoryFactory(merchant=other_own_store)
    assert client.patch(url, {"category": own_but_other_store.pk}).status_code == 400


def test_merchant_cannot_touch_another_merchants_data(client_for):
    product = ProductFactory()
    option = OptionFactory(group__product=product)
    intruder = client_for(UserFactory(role=Role.MERCHANT))

    assert intruder.get("/api/v1/merchant/products/").json()["count"] == 0
    for url in (
        f"/api/v1/merchant/stores/{product.merchant_id}/",
        f"/api/v1/merchant/products/{product.pk}/",
        f"/api/v1/merchant/option-groups/{option.group_id}/",
        f"/api/v1/merchant/options/{option.pk}/",
    ):
        assert intruder.patch(url, {"name": "hackeado"}).status_code == 404
    created = intruder.post(
        "/api/v1/merchant/products/",
        {"merchant": product.merchant_id, "name": "x", "price": "1"},
    )
    assert created.status_code == 400
    assert Product.objects.count() == 1


@pytest.mark.parametrize("role", [Role.CUSTOMER, Role.COURIER])
@pytest.mark.parametrize("resource", ["stores", "categories", "products", "options"])
def test_merchant_area_denies_other_roles(client_for, role, resource):
    url = f"/api/v1/merchant/{resource}/"

    assert client_for(UserFactory(role=role)).get(url).status_code == 403
    assert client_for().get(url).status_code == 401


def test_image_upload_is_limited(client_for, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    product = ProductFactory()
    client = client_for(product.merchant.owner)
    url = f"/api/v1/merchant/products/{product.pk}/"

    assert client.patch(url, {"image": png()}, format="multipart").status_code == 200
    gif = png("foto.gif")
    assert client.patch(url, {"image": gif}, format="multipart").status_code == 400
    settings.MAX_IMAGE_UPLOAD_BYTES = 10
    assert client.patch(url, {"image": png()}, format="multipart").status_code == 400


def test_merchant_moves_own_order_through_the_kitchen(client_for):
    order = make_order()
    client = client_for(order.merchant.owner)
    base = f"/api/v1/orders/{order.pk}/"

    assert client.get(base).json()["allowed_actions"] == ["accept", "cancel"]
    for action in ("accept", "prepare", "ready"):
        assert client.post(f"{base}{action}/").status_code == 200

    order.refresh_from_db()
    assert order.status == OrderStatus.READY
    assert client.post(f"{base}deliver/").status_code == 409

    intruder = client_for(UserFactory(role=Role.MERCHANT))
    assert intruder.post(f"{base}cancel/").status_code == 404
