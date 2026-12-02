from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.db import models
from django.db.models import F, Q

from apps.common.models import TimeStampedModel
from apps.orders.states import OrderStatus


class PaymentMethod(models.TextChoices):
    CASH = "cash", "Efectivo"
    CARD = "card", "Tarjeta"
    YAPPY = "yappy", "Yappy"


class Checkout(TimeStampedModel):
    """Compra del cliente. Agrupa un pedido por cada comercio involucrado."""

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="checkouts"
    )
    payment_method = models.CharField(max_length=20, choices=PaymentMethod)
    total = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "compra"
        verbose_name_plural = "compras"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Compra #{self.pk}"


class Order(TimeStampedModel):
    """Pedido a un único comercio. Los datos de entrega y los precios son una *copia*
    tomada al comprar: cambios posteriores del catálogo o de la dirección no lo alteran."""

    checkout = models.ForeignKey(Checkout, on_delete=models.PROTECT, related_name="orders")
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders"
    )
    merchant = models.ForeignKey(
        "merchants.Merchant", on_delete=models.PROTECT, related_name="orders"
    )
    courier = models.ForeignKey(
        "accounts.CourierProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    status = models.CharField(
        max_length=20, choices=OrderStatus, default=OrderStatus.PENDING, db_index=True
    )
    payment_method = models.CharField(max_length=20, choices=PaymentMethod)
    notes = models.CharField("notas para el comercio", max_length=300, blank=True)

    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=8, decimal_places=2)
    total = models.DecimalField(max_digits=10, decimal_places=2)

    # Copia de los datos de entrega y de contacto
    customer_name = models.CharField(max_length=150)
    customer_phone = models.CharField(max_length=20, blank=True)
    delivery_label = models.CharField(max_length=60)
    delivery_address = models.CharField(max_length=255)
    delivery_reference = models.CharField(max_length=255, blank=True)
    delivery_location = gis_models.PointField(geography=True, srid=4326)

    class Meta:
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"], name="order_status_created_idx")]
        constraints = [
            models.CheckConstraint(
                condition=Q(total=F("subtotal") + F("delivery_fee")), name="order_total_consistent"
            ),
            models.CheckConstraint(
                condition=Q(subtotal__gte=0) & Q(delivery_fee__gte=0),
                name="order_amounts_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"Pedido #{self.pk} ({self.status})"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.SET_NULL, null=True, related_name="+"
    )
    product_name = models.CharField(max_length=150)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveSmallIntegerField()
    notes = models.CharField(max_length=200, blank=True)
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "ítem del pedido"
        verbose_name_plural = "ítems del pedido"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gte=1), name="orderitem_quantity_positive")
        ]

    def __str__(self) -> str:
        return f"{self.quantity} × {self.product_name}"


class OrderItemOption(models.Model):
    item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name="options")
    name = models.CharField(max_length=100)
    price_delta = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self) -> str:
        return self.name


class OrderStatusChange(models.Model):
    """Historial inmutable del pedido (auditoría). Un cambio con el mismo estado de origen y
    destino es un evento informativo, por ejemplo la asignación de un repartidor."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField(max_length=20, choices=OrderStatus, blank=True)
    to_status = models.CharField(max_length=20, choices=OrderStatus)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "cambio de estado"
        verbose_name_plural = "historial de estados"
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"{self.order_id}: {self.from_status or '∅'} → {self.to_status}"
