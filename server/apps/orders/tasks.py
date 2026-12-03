from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from apps.orders import services
from apps.orders.models import Order
from apps.orders.states import OrderStatus


@shared_task  # type: ignore[untyped-decorator]
def expire_pending_orders() -> int:
    """Cancela los pedidos que ningún comercio aceptó a tiempo (o que no se pagaron)."""
    cutoff = timezone.now() - timedelta(minutes=settings.ORDER_PENDING_TIMEOUT_MINUTES)
    stale = Order.objects.filter(status=OrderStatus.PENDING, created_at__lt=cutoff)
    return sum(services.expire_order(order_id=pk) for pk in stale.values_list("pk", flat=True))
