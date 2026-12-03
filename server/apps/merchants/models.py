from __future__ import annotations

from datetime import datetime

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.text import slugify

from apps.common.models import ApprovalStatus, TimeStampedModel


class Merchant(TimeStampedModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="merchants",
        verbose_name="propietario",
    )
    name = models.CharField("nombre", max_length=150)
    slug = models.SlugField("slug", max_length=170, unique=True, blank=True)
    description = models.TextField("descripción", blank=True)
    phone = models.CharField("teléfono", max_length=20, blank=True)
    address_line = models.CharField("dirección", max_length=255)
    # geography=True: las distancias se calculan en metros sobre el esferoide
    location = gis_models.PointField("ubicación", geography=True, srid=4326)
    delivery_radius_m = models.PositiveIntegerField("radio de entrega (m)", default=4000)
    delivery_fee = models.DecimalField("costo de envío", max_digits=8, decimal_places=2, default=0)
    logo = models.ImageField("logo", upload_to="merchants/logos/", blank=True)
    is_open = models.BooleanField("abierto (interruptor manual)", default=False)
    approval_status = models.CharField(
        "aprobación", max_length=20, choices=ApprovalStatus, default=ApprovalStatus.PENDING
    )

    class Meta:
        verbose_name = "comercio"
        verbose_name_plural = "comercios"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(delivery_fee__gte=0), name="merchant_delivery_fee_non_negative"
            ),
            models.CheckConstraint(
                condition=Q(delivery_radius_m__gt=0), name="merchant_delivery_radius_positive"
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args: object, **kwargs: object) -> None:
        if not self.slug:
            self.slug = self._unique_slug()
        super().save(*args, **kwargs)  # type: ignore[arg-type]

    def _unique_slug(self) -> str:
        base = slugify(self.name)[:150] or "comercio"
        slug, n = base, 2
        while Merchant.objects.filter(slug=slug).exists():
            slug = f"{base}-{n}"
            n += 1
        return slug

    def is_accepting_orders(self, at: datetime | None = None) -> bool:
        """Aprobado, con el interruptor abierto y dentro de su horario (si lo definió)."""
        if self.approval_status != ApprovalStatus.APPROVED or not self.is_open:
            return False
        slots = self.hours.all()  # aprovecha prefetch_related("hours") en los listados
        if not slots:
            return True
        local = timezone.localtime(at or timezone.now())
        return any(
            slot.weekday == local.weekday() and slot.opens_at <= local.time() < slot.closes_at
            for slot in slots
        )


class BusinessHours(models.Model):
    """Franja horaria de atención. Un turno que cruza la medianoche se registra en dos filas."""

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Lunes"
        TUESDAY = 1, "Martes"
        WEDNESDAY = 2, "Miércoles"
        THURSDAY = 3, "Jueves"
        FRIDAY = 4, "Viernes"
        SATURDAY = 5, "Sábado"
        SUNDAY = 6, "Domingo"

    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, related_name="hours")
    weekday = models.PositiveSmallIntegerField("día", choices=Weekday)
    opens_at = models.TimeField("abre")
    closes_at = models.TimeField("cierra")

    class Meta:
        verbose_name = "horario"
        verbose_name_plural = "horarios"
        ordering = ["merchant", "weekday", "opens_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(opens_at__lt=F("closes_at")), name="hours_opens_before_closes"
            ),
            models.UniqueConstraint(
                fields=["merchant", "weekday", "opens_at"], name="hours_unique_slot"
            ),
        ]

    def __str__(self) -> str:
        day = self.get_weekday_display()
        return f"{self.merchant} · {day} {self.opens_at:%H:%M}-{self.closes_at:%H:%M}"
