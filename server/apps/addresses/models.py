from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.db import models
from django.db.models import Q

from apps.common.models import TimeStampedModel


class Address(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="addresses"
    )
    label = models.CharField("etiqueta", max_length=60, help_text="Ej.: Casa, Trabajo")
    line = models.CharField("dirección", max_length=255)
    reference = models.CharField("referencia", max_length=255, blank=True)
    location = gis_models.PointField("ubicación", geography=True, srid=4326)
    is_default = models.BooleanField("predeterminada", default=False)

    class Meta:
        verbose_name = "dirección"
        verbose_name_plural = "direcciones"
        ordering = ["-is_default", "-updated_at"]
        constraints = [
            # Como máximo una dirección predeterminada por usuario
            models.UniqueConstraint(
                fields=["user"], condition=Q(is_default=True), name="address_one_default_per_user"
            )
        ]

    def __str__(self) -> str:
        return f"{self.label} · {self.line}"
