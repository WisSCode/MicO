from django.contrib.gis.db import models as gis_models
from django.db import models


class CourierLocation(models.Model):
    """Última ubicación conocida de cada repartidor (una fila por repartidor)."""

    courier = models.OneToOneField(
        "accounts.CourierProfile", on_delete=models.CASCADE, related_name="last_location"
    )
    location = gis_models.PointField("ubicación", geography=True, srid=4326)
    updated_at = models.DateTimeField("actualizada el", auto_now=True)

    class Meta:
        verbose_name = "ubicación de repartidor"
        verbose_name_plural = "ubicaciones de repartidores"

    def __str__(self) -> str:
        return f"{self.courier} @ {self.updated_at:%H:%M:%S}"
