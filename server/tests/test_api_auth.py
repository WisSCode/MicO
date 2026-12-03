from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import CourierProfile, Role, User
from apps.common.models import ApprovalStatus
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = f"Prueba-{uuid4().hex}"  # generada en cada ejecución
COOKIE = "mico_refresh"


def register(client: APIClient, **overrides: str):
    data = {"email": "ana@example.com", "password": PASSWORD, "full_name": "Ana"} | overrides
    return client.post("/api/v1/auth/register/", data)


def make_user(**kwargs: object) -> User:
    return User.objects.create_user("ana@example.com", PASSWORD, **kwargs)


def login(client: APIClient, password: str = PASSWORD, email: str = "ana@example.com"):
    return client.post("/api/v1/auth/login/", {"email": email, "password": password})


def verification_data(mail, password: str = PASSWORD) -> dict[str, str]:
    link = next(line for line in mail.body.splitlines() if line.startswith("http"))
    query = parse_qs(urlsplit(link).query)
    return {"uid": query["uid"][0], "token": query["token"][0], "password": password}


def verify(client: APIClient, data: dict[str, str]):
    return client.post("/api/v1/auth/verify-email/", data)


def test_register_then_verify_opens_the_session(mailoutbox):
    client = APIClient()

    registered = register(client)

    assert registered.status_code == 202
    assert COOKIE not in registered.cookies
    assert User.objects.get().email_pending
    assert login(client).status_code == 401

    response = verify(client, verification_data(mailoutbox[0]))

    assert response.status_code == 200
    assert response.json()["access"]
    assert "refresh" not in response.json()
    cookie = response.cookies[COOKIE]
    assert cookie["httponly"]
    assert cookie["samesite"] == "Lax"
    assert cookie["path"] == "/api/v1/auth/"
    assert cookie["secure"]
    assert not User.objects.get().email_pending
    assert verify(client, verification_data(mailoutbox[0])).status_code == 400  # un solo uso


def test_register_does_not_reveal_existing_accounts(mailoutbox):
    fresh = register(APIClient(), email="nueva@example.com")
    make_user()

    taken = register(APIClient(), email="ANA@example.com")

    assert (taken.status_code, taken.json()) == (fresh.status_code, fresh.json())
    assert User.objects.count() == 2
    assert mailoutbox[-1].to == ["ana@example.com"]
    assert "Ya tienes una cuenta" in mailoutbox[-1].subject
    assert login(APIClient()).status_code == 200  # la cuenta original no cambia


def test_verification_requires_the_password_of_the_latest_registration(mailoutbox):
    register(APIClient(), password="clave-del-intruso-1")
    register(APIClient())  # la dueña del correo se registra después

    stale = verify(APIClient(), verification_data(mailoutbox[0], "clave-del-intruso-1"))
    wrong = verify(APIClient(), verification_data(mailoutbox[1], "clave-del-intruso-1"))
    right = verify(APIClient(), verification_data(mailoutbox[1]))

    assert [stale.status_code, wrong.status_code, right.status_code] == [400, 400, 200]
    assert User.objects.count() == 1


@pytest.mark.parametrize("uid", ["???", "OTk5OQ"])
def test_verification_rejects_garbage(uid):
    response = verify(APIClient(), {"uid": uid, "token": "x", "password": PASSWORD})

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_verification"


def test_register_courier_is_pending_approval():
    assert register(APIClient(), role="courier", vehicle_type="bicycle").status_code == 202

    profile = CourierProfile.objects.get()
    assert profile.approval_status == ApprovalStatus.PENDING


@pytest.mark.parametrize(
    ("overrides", "field"),
    [({"role": "admin"}, "role"), ({"password": "123"}, "password")],
)
def test_register_rejects_invalid_data(overrides, field):
    response = register(APIClient(), **overrides)

    assert response.status_code == 400
    assert response["Content-Type"] == "application/problem+json"
    assert field in response.json()["errors"]
    assert not User.objects.exists()


def test_login_ignores_email_case_and_authenticates_requests():
    make_user()
    client = APIClient()

    response = login(client, email="Ana@Example.com")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")

    assert response.status_code == 200
    assert client.get("/api/v1/auth/me/").json()["email"] == "ana@example.com"


@pytest.mark.parametrize("active", [True, False])
def test_login_failures_look_the_same(active):
    make_user(is_active=active)

    response = login(APIClient(), password="incorrecta" if active else PASSWORD)

    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_login_is_throttled():
    client = APIClient()
    statuses = [login(client).status_code for _ in range(6)]

    assert statuses == [401] * 5 + [429]


def test_refresh_rotates_and_blacklists_previous_token():
    make_user()
    client = APIClient()
    old = login(client).cookies[COOKIE].value

    rotated = client.post("/api/v1/auth/refresh/")
    assert rotated.status_code == 200
    assert rotated.cookies[COOKIE].value != old

    client.cookies[COOKIE] = old
    assert client.post("/api/v1/auth/refresh/").status_code == 401


def test_refresh_without_cookie_or_with_inactive_user():
    user = make_user()
    client = APIClient()
    assert client.post("/api/v1/auth/refresh/").status_code == 401

    login(client)
    user.is_active = False
    user.save()
    assert client.post("/api/v1/auth/refresh/").status_code == 401


def test_logout_revokes_the_session():
    make_user()
    client = APIClient()
    token = login(client).cookies[COOKIE].value

    response = client.post("/api/v1/auth/logout/")
    assert response.status_code == 204
    assert response.cookies[COOKIE].value == ""

    client.cookies[COOKIE] = token
    assert client.post("/api/v1/auth/refresh/").status_code == 401
    assert client.post("/api/v1/auth/logout/").status_code == 204  # idempotente


def test_logout_revokes_access_tokens_immediately():
    make_user()
    client, other_device = APIClient(), APIClient()
    first_access = login(client).json()["access"]
    rotated_access = client.post("/api/v1/auth/refresh/").json()["access"]
    other_access = login(other_device).json()["access"]

    def me(access: str) -> int:
        header = {"HTTP_AUTHORIZATION": f"Bearer {access}"}
        return APIClient().get("/api/v1/auth/me/", **header).status_code

    assert me(first_access) == 200
    client.post("/api/v1/auth/logout/")

    assert [me(first_access), me(rotated_access)] == [401, 401]
    assert me(other_access) == 200  # las demás sesiones siguen abiertas


def test_tokens_without_session_are_rejected():
    access = str(RefreshToken.for_user(make_user()).access_token)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

    assert client.get("/api/v1/auth/me/").status_code == 401


def test_admin_login_is_throttled(client):
    data = {"username": "admin@example.com", "password": "incorrecta"}

    statuses = [client.post("/admin/login/", data).status_code for _ in range(6)]

    assert statuses == [200] * 5 + [429]
    assert client.get("/admin/login/").status_code == 200


def test_cookie_endpoints_reject_foreign_origins():
    make_user()
    client = APIClient()
    login(client)

    foreign = client.post("/api/v1/auth/refresh/", HTTP_ORIGIN="https://evil.example")
    allowed = client.post("/api/v1/auth/refresh/", HTTP_ORIGIN="http://localhost:5173")

    assert foreign.status_code == 403
    assert allowed.status_code == 200


def test_me_updates_profile_but_not_role_or_email(client_for):
    user = UserFactory()

    response = client_for(user).patch(
        "/api/v1/auth/me/",
        {"full_name": "Nuevo", "role": Role.ADMIN, "email": "otro@example.com"},
    )

    user.refresh_from_db()
    assert response.status_code == 200
    assert (user.full_name, user.role) == ("Nuevo", Role.CUSTOMER)
    assert user.email != "otro@example.com"


def test_me_requires_authentication():
    assert APIClient().get("/api/v1/auth/me/").status_code == 401
