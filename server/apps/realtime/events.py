"""Publicación de eventos. El servidor decide quién recibe cada uno: el cliente no se
suscribe a nada, así que no puede escuchar pedidos ajenos.

Los eventos solo avisan (ids y estado); los datos completos se piden a la API REST.
"""

from collections.abc import Iterable
from functools import partial
from typing import Any

import structlog
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from apps.delivery.models import CourierLocation
from apps.delivery.selectors import available_couriers_near
from apps.orders.models import Order
from apps.orders.states import OrderStatus

logger = structlog.get_logger("mico.realtime")


def user_group(user_id: int) -> str:
    return f"user_{user_id}"


def _send(user_ids: Iterable[int], event: dict[str, Any]) -> None:
    """El tiempo real es un extra: si Redis falla, la operación ya guardada no se rompe."""
    try:
        layer = get_channel_layer()
        for user_id in set(user_ids):
            async_to_sync(layer.group_send)(
                user_group(user_id), {"type": "push.event", "event": event}
            )
    except Exception:
        logger.exception("realtime_publish_failed", event_type=event["type"])


def _order_changed(order_id: int) -> None:
    order = Order.objects.select_related("merchant", "courier").get(pk=order_id)
    recipients = [order.customer_id, order.merchant.owner_id]
    if order.courier:
        recipients.append(order.courier.user_id)
    _send(recipients, {"type": "order.updated", "order_id": order.pk, "status": order.status})

    if order.status == OrderStatus.READY and order.courier is None:
        nearby = available_couriers_near(point=order.merchant.location)
        _send(
            [courier.user_id for courier in nearby],
            {"type": "order.available", "order_id": order.pk},
        )


def order_changed(order_id: int) -> None:
    """Avisa tras confirmarse la transacción (nunca de cambios que se deshagan)."""
    transaction.on_commit(partial(_order_changed, order_id), robust=True)


def _courier_moved(location: CourierLocation) -> None:
    """Solo lo ven quienes esperan a ese repartidor ahora: el comercio mientras va a recoger
    y el cliente cuando el pedido va en camino."""
    event = {
        "type": "courier.location",
        "location": {"latitude": location.location.y, "longitude": location.location.x},
        "at": location.updated_at.isoformat(),
    }
    orders = Order.objects.select_related("merchant").filter(
        courier_id=location.courier_id,
        status__in=(OrderStatus.READY, OrderStatus.ON_THE_WAY),
    )
    for order in orders:
        recipient = (
            order.merchant.owner_id if order.status == OrderStatus.READY else order.customer_id
        )
        _send([recipient], event | {"order_id": order.pk})


def courier_moved(location: CourierLocation) -> None:
    transaction.on_commit(partial(_courier_moved, location), robust=True)
