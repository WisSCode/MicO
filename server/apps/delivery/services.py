"""Casos de uso de reparto: disponibilidad, ubicación y asignación de pedidos."""

from decimal import Decimal

from django.db import transaction

from apps.accounts.models import CourierProfile
from apps.common.exceptions import Conflict, Forbidden, NotFound
from apps.common.geo import point_from_lat_lng
from apps.common.models import ApprovalStatus
from apps.delivery.models import CourierLocation
from apps.orders.models import Order, OrderStatusChange
from apps.orders.states import OrderStatus
from apps.realtime import events


def _assert_approved(courier: CourierProfile) -> None:
    if courier.approval_status != ApprovalStatus.APPROVED:
        raise Forbidden("Tu cuenta de repartidor aún no está aprobada.")


@transaction.atomic
def set_availability(*, courier: CourierProfile, availability: str) -> CourierProfile:
    """Conecta o desconecta al repartidor. No se puede cambiar manualmente mientras entrega."""
    courier = CourierProfile.objects.select_for_update().get(pk=courier.pk)
    _assert_approved(courier)
    if availability not in (
        CourierProfile.Availability.AVAILABLE,
        CourierProfile.Availability.OFFLINE,
    ):
        raise Conflict("Solo puedes ponerte «Disponible» o «Fuera de línea».")
    if courier.availability == CourierProfile.Availability.BUSY:
        raise Conflict("No puedes cambiar tu disponibilidad con un pedido en curso.")
    courier.availability = availability
    courier.save(update_fields=["availability", "updated_at"])
    return courier


def update_location(
    *, courier: CourierProfile, latitude: float | Decimal, longitude: float | Decimal
) -> CourierLocation:
    """Guarda la última posición conocida (una sola fila por repartidor)."""
    _assert_approved(courier)
    location, _ = CourierLocation.objects.update_or_create(
        courier=courier, defaults={"location": point_from_lat_lng(latitude, longitude)}
    )
    events.courier_moved(location)
    return location


@transaction.atomic
def assign_courier(*, order_id: int, courier: CourierProfile) -> Order:
    """Asigna un pedido «listo» al repartidor. Es atómico: si dos repartidores lo intentan a la
    vez, el segundo recibe un conflicto. Orden de bloqueo: pedido y luego repartidor (igual que
    ``transition_order``) para evitar interbloqueos."""
    try:
        order = Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist as exc:
        raise NotFound("El pedido no existe.") from exc
    courier = CourierProfile.objects.select_for_update().get(pk=courier.pk)

    _assert_approved(courier)
    if courier.availability != CourierProfile.Availability.AVAILABLE:
        raise Conflict("Debes estar «Disponible» para tomar un pedido.")
    if order.status != OrderStatus.READY:
        raise Conflict("El pedido no está listo para ser recogido.")
    if order.courier_id is not None:
        raise Conflict("Otro repartidor ya tomó este pedido.")

    order.courier = courier
    order.save(update_fields=["courier", "updated_at"])
    courier.availability = CourierProfile.Availability.BUSY
    courier.save(update_fields=["availability", "updated_at"])
    OrderStatusChange.objects.create(
        order=order,
        from_status=order.status,
        to_status=order.status,
        actor=courier.user,
        note="Repartidor asignado",
    )
    events.order_changed(order.pk)
    return order
