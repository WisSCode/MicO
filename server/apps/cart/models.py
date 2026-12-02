from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.common.models import TimeStampedModel


class Cart(TimeStampedModel):
    """Carrito único por usuario. Puede mezclar productos de varios comercios."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart"
    )

    class Meta:
        verbose_name = "carrito"
        verbose_name_plural = "carritos"

    def __str__(self) -> str:
        return f"Carrito de {self.user}"


class CartItem(TimeStampedModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="+")
    quantity = models.PositiveSmallIntegerField("cantidad", default=1)
    notes = models.CharField("notas", max_length=200, blank=True)
    options = models.ManyToManyField("catalog.Option", blank=True, related_name="+")

    class Meta:
        verbose_name = "ítem del carrito"
        verbose_name_plural = "ítems del carrito"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gte=1), name="cartitem_quantity_positive")
        ]

    def __str__(self) -> str:
        return f"{self.quantity} × {self.product}"
