from typing import Any

from django.db import models


def save_instance[M: models.Model](instance: M, **changes: Any) -> M:
    """Aplica cambios, valida el modelo completo (incluidas restricciones) y guarda."""
    for field, value in changes.items():
        setattr(instance, field, value)
    instance.full_clean()
    instance.save()
    return instance
