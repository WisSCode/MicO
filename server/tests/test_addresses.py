import pytest

from apps.accounts.models import User
from apps.addresses.models import Address
from apps.addresses.services import (
    create_address,
    delete_address,
    get_address,
    set_default_address,
)
from apps.common.exceptions import NotFound, ValidationFailed
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _create(user: User, label: str = "Casa", *, is_default: bool = False) -> Address:
    return create_address(
        user=user,
        label=label,
        line="Calle 1",
        latitude=8.97,
        longitude=-79.52,
        is_default=is_default,
    )


def test_first_address_becomes_default() -> None:
    user = UserFactory()

    assert _create(user).is_default is True
    assert _create(user, "Trabajo").is_default is False


def test_new_default_replaces_previous_one() -> None:
    user = UserFactory()
    first = _create(user)
    second = _create(user, "Trabajo", is_default=True)

    first.refresh_from_db()
    assert not first.is_default
    assert second.is_default
    assert Address.objects.filter(user=user, is_default=True).count() == 1


def test_coordinates_are_stored_as_longitude_latitude_point() -> None:
    address = _create(UserFactory())

    assert address.location.x == pytest.approx(-79.52)
    assert address.location.y == pytest.approx(8.97)


@pytest.mark.parametrize(("lat", "lng"), [(91, 0), (-91, 0), (0, 181), (0, -181), ("x", 0)])
def test_invalid_coordinates_are_rejected(lat: object, lng: object) -> None:
    with pytest.raises(ValidationFailed):
        create_address(
            user=UserFactory(),
            label="X",
            line="Y",
            latitude=lat,  # type: ignore[arg-type]
            longitude=lng,  # type: ignore[arg-type]
        )


def test_set_default_switches_flag() -> None:
    user = UserFactory()
    first = _create(user)
    second = _create(user, "Trabajo")

    set_default_address(user=user, address_id=second.id)

    first.refresh_from_db()
    second.refresh_from_db()
    assert not first.is_default
    assert second.is_default


def test_cannot_access_someone_elses_address() -> None:
    owner, intruder = UserFactory(), UserFactory()
    address = _create(owner)

    with pytest.raises(NotFound):
        get_address(user=intruder, address_id=address.id)
    with pytest.raises(NotFound):
        delete_address(user=intruder, address_id=address.id)
    with pytest.raises(NotFound):
        set_default_address(user=intruder, address_id=address.id)


def test_deleting_default_promotes_another_address() -> None:
    user = UserFactory()
    default = _create(user)
    other = _create(user, "Trabajo")

    delete_address(user=user, address_id=default.id)

    other.refresh_from_db()
    assert other.is_default
    assert not Address.objects.filter(pk=default.pk).exists()


def test_deleting_last_address_leaves_none() -> None:
    user = UserFactory()
    only = _create(user)

    delete_address(user=user, address_id=only.id)

    assert not Address.objects.filter(user=user).exists()


def test_deleting_non_default_keeps_default() -> None:
    user = UserFactory()
    default = _create(user)
    other = _create(user, "Trabajo")

    delete_address(user=user, address_id=other.id)

    default.refresh_from_db()
    assert default.is_default
    assert str(default).startswith("Casa")
