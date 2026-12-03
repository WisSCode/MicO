"""Máquina de estados del pedido: única fuente de verdad de las transiciones permitidas."""

from django.db import models

from apps.accounts.models import Role


class OrderStatus(models.TextChoices):
    PENDING = "pending", "Pendiente"
    ACCEPTED = "accepted", "Aceptado"
    PREPARING = "preparing", "En preparación"
    READY = "ready", "Listo para recoger"
    ON_THE_WAY = "on_the_way", "En camino"
    DELIVERED = "delivered", "Entregado"
    CANCELLED = "cancelled", "Cancelado"


S = OrderStatus
CUSTOMER, MERCHANT, COURIER, ADMIN = Role.CUSTOMER, Role.MERCHANT, Role.COURIER, Role.ADMIN

# estado actual -> {estado siguiente: roles que pueden ejecutar el cambio}
# Además del rol, el servicio verifica la titularidad (el cliente del pedido, el dueño del
# comercio, el repartidor asignado). ADMIN puede ejecutar cualquier transición válida.
TRANSITIONS: dict[str, dict[str, frozenset[str]]] = {
    S.PENDING: {
        S.ACCEPTED: frozenset({MERCHANT, ADMIN}),
        S.CANCELLED: frozenset({CUSTOMER, MERCHANT, ADMIN}),
    },
    S.ACCEPTED: {
        S.PREPARING: frozenset({MERCHANT, ADMIN}),
        S.CANCELLED: frozenset({MERCHANT, ADMIN}),
    },
    S.PREPARING: {
        S.READY: frozenset({MERCHANT, ADMIN}),
        S.CANCELLED: frozenset({MERCHANT, ADMIN}),
    },
    S.READY: {
        S.ON_THE_WAY: frozenset({COURIER, ADMIN}),
        S.CANCELLED: frozenset({MERCHANT, ADMIN}),
    },
    S.ON_THE_WAY: {
        S.DELIVERED: frozenset({COURIER, ADMIN}),
    },
}

TERMINAL_STATUSES = frozenset({S.DELIVERED, S.CANCELLED})
ACTIVE_STATUSES = frozenset({S.PENDING, S.ACCEPTED, S.PREPARING, S.READY, S.ON_THE_WAY})

# Nombre del endpoint de acción que lleva a cada estado
ACTION_BY_STATUS: dict[str, str] = {
    S.ACCEPTED: "accept",
    S.PREPARING: "prepare",
    S.READY: "ready",
    S.ON_THE_WAY: "pick-up",
    S.DELIVERED: "deliver",
    S.CANCELLED: "cancel",
}


def allowed_actions(*, status: str, role: str, has_courier: bool, paid: bool) -> list[str]:
    """Acciones disponibles para un rol sobre un pedido que ya puede ver."""
    return [
        ACTION_BY_STATUS[target]
        for target, roles in TRANSITIONS.get(status, {}).items()
        if role in roles
        and (target != S.ON_THE_WAY or has_courier)
        and (target != S.ACCEPTED or paid)
    ]
