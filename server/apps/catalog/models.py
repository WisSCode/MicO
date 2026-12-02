from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.common.models import TimeStampedModel


class Category(TimeStampedModel):
    merchant = models.ForeignKey(
        "merchants.Merchant", on_delete=models.CASCADE, related_name="categories"
    )
    name = models.CharField("nombre", max_length=100)
    position = models.PositiveSmallIntegerField("posición", default=0)

    class Meta:
        verbose_name = "categoría"
        verbose_name_plural = "categorías"
        ordering = ["merchant", "position", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["merchant", "name"], name="category_unique_per_merchant"
            )
        ]

    def __str__(self) -> str:
        return f"{self.merchant} · {self.name}"


class Product(TimeStampedModel):
    merchant = models.ForeignKey(
        "merchants.Merchant", on_delete=models.CASCADE, related_name="products"
    )
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="products"
    )
    name = models.CharField("nombre", max_length=150)
    description = models.TextField("descripción", blank=True)
    price = models.DecimalField("precio", max_digits=8, decimal_places=2)
    image = models.ImageField("imagen", upload_to="products/", blank=True)
    is_available = models.BooleanField("disponible", default=True)

    class Meta:
        verbose_name = "producto"
        verbose_name_plural = "productos"
        ordering = ["merchant", "name"]
        constraints = [
            models.CheckConstraint(condition=Q(price__gte=0), name="product_price_non_negative")
        ]

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        if self.category_id and self.category.merchant_id != self.merchant_id:  # type: ignore[union-attr]
            raise ValidationError({"category": "La categoría pertenece a otro comercio."})


class OptionGroup(models.Model):
    """Grupo de opciones de un producto (p. ej. «Tamaño», «Extras»)."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="option_groups")
    name = models.CharField("nombre", max_length=100)
    min_select = models.PositiveSmallIntegerField("mínimo a elegir", default=0)
    max_select = models.PositiveSmallIntegerField("máximo a elegir", default=1)

    class Meta:
        verbose_name = "grupo de opciones"
        verbose_name_plural = "grupos de opciones"
        ordering = ["product", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(max_select__gte=F("min_select")) & Q(max_select__gte=1),
                name="optiongroup_max_gte_min_and_one",
            )
        ]

    def __str__(self) -> str:
        return f"{self.product} · {self.name}"


class Option(models.Model):
    group = models.ForeignKey(OptionGroup, on_delete=models.CASCADE, related_name="options")
    name = models.CharField("nombre", max_length=100)
    price_delta = models.DecimalField(
        "recargo", max_digits=8, decimal_places=2, default=0, help_text="Se suma al precio base."
    )
    is_available = models.BooleanField("disponible", default=True)

    class Meta:
        verbose_name = "opción"
        verbose_name_plural = "opciones"
        ordering = ["group", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(price_delta__gte=0), name="option_delta_non_negative"
            )
        ]

    def __str__(self) -> str:
        return self.name
