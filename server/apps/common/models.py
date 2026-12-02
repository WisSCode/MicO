from django.db import models


class TimeStampedModel(models.Model):
    """Agrega fechas de creación y actualización a cualquier modelo."""

    created_at = models.DateTimeField("creado el", auto_now_add=True)
    updated_at = models.DateTimeField("actualizado el", auto_now=True)

    class Meta:
        abstract = True


class ApprovalStatus(models.TextChoices):
    """Estado de aprobación de comercios y repartidores (los aprueba un administrador)."""

    PENDING = "pending", "Pendiente de aprobación"
    APPROVED = "approved", "Aprobado"
    SUSPENDED = "suspended", "Suspendido"
