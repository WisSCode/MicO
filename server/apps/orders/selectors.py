"""Consultas de lectura de pedidos, ya limitadas a lo que cada rol puede ver."""

from django.db.models import QuerySet

from apps.accounts.models import Role, User
from apps.orders.models import Order


def orders_for_user(user: User) -> QuerySet[Order]:
    queryset = Order.objects.select_related(
        "merchant", "courier__user", "checkout__payment"
    ).prefetch_related("items__options", "history")
    match user.role:
        case Role.CUSTOMER:
            return queryset.filter(customer=user)
        case Role.MERCHANT:
            return queryset.filter(merchant__owner=user)
        case Role.COURIER:
            return queryset.filter(courier__user=user)
        case Role.ADMIN:
            return queryset
        case _:
            return queryset.none()
