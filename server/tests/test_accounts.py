import pytest
from django.db import IntegrityError, transaction

from apps.accounts.models import Role, User
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_create_user_normalizes_email_and_hashes_password() -> None:
    user = User.objects.create_user("Persona@Example.COM", "clave-segura-123")

    assert user.email == "persona@example.com"
    assert user.check_password("clave-segura-123")
    assert user.password != "clave-segura-123"
    assert user.role == Role.CUSTOMER
    assert not user.is_staff


def test_create_user_requires_email() -> None:
    with pytest.raises(ValueError, match="obligatorio"):
        User.objects.create_user("", "x")


def test_create_superuser_gets_admin_role_and_flags() -> None:
    admin = User.objects.create_superuser("root@example.com", "clave-segura-123")

    assert admin.role == Role.ADMIN
    assert admin.is_staff
    assert admin.is_superuser


def test_create_superuser_rejects_non_staff() -> None:
    with pytest.raises(ValueError, match="is_staff"):
        User.objects.create_superuser("root@example.com", "x", is_staff=False)


def test_email_is_unique_ignoring_case() -> None:
    UserFactory(email="mixto@example.com")

    with pytest.raises(IntegrityError), transaction.atomic():
        UserFactory(email="MIXTO@example.com")


def test_display_name_falls_back_to_email_prefix() -> None:
    assert UserFactory(full_name="Ana Pérez").display_name == "Ana Pérez"
    assert UserFactory(full_name="", email="sin.nombre@example.com").display_name == "sin.nombre"
    assert str(UserFactory(email="a@example.com")) == "a@example.com"
