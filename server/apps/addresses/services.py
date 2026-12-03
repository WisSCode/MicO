from decimal import Decimal
from typing import Any

from django.db import transaction

from apps.accounts.models import User
from apps.addresses.models import Address
from apps.common.exceptions import NotFound
from apps.common.geo import point_from_lat_lng
from apps.common.services import save_instance


def get_address(*, user: User, address_id: int) -> Address:
    """Devuelve la dirección solo si pertenece al usuario (evita acceder a las ajenas)."""
    try:
        return Address.objects.get(pk=address_id, user=user)
    except Address.DoesNotExist as exc:
        raise NotFound("La dirección no existe.") from exc


@transaction.atomic
def create_address(
    *,
    user: User,
    label: str,
    line: str,
    latitude: float | Decimal,
    longitude: float | Decimal,
    reference: str = "",
    is_default: bool = False,
) -> Address:
    """Crea una dirección. La primera del usuario queda como predeterminada."""
    location = point_from_lat_lng(latitude, longitude)
    make_default = is_default or not Address.objects.filter(user=user).exists()
    if make_default:
        Address.objects.filter(user=user, is_default=True).update(is_default=False)
    return Address.objects.create(
        user=user,
        label=label,
        line=line,
        reference=reference,
        location=location,
        is_default=make_default,
    )


@transaction.atomic
def update_address(*, user: User, address_id: int, **changes: Any) -> Address:
    """Edita una dirección propia (la predeterminada se cambia aparte)."""
    return save_instance(get_address(user=user, address_id=address_id), **changes)


@transaction.atomic
def set_default_address(*, user: User, address_id: int) -> Address:
    address = get_address(user=user, address_id=address_id)
    Address.objects.filter(user=user, is_default=True).exclude(pk=address.pk).update(
        is_default=False
    )
    address.is_default = True
    address.save(update_fields=["is_default", "updated_at"])
    return address


@transaction.atomic
def delete_address(*, user: User, address_id: int) -> None:
    """Elimina la dirección; si era la predeterminada, promueve la más reciente que quede."""
    address = get_address(user=user, address_id=address_id)
    was_default = address.is_default
    address.delete()
    if was_default:
        replacement = Address.objects.filter(user=user).order_by("-updated_at").first()
        if replacement:
            replacement.is_default = True
            replacement.save(update_fields=["is_default", "updated_at"])
