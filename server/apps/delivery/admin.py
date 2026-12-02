from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from apps.delivery.models import CourierLocation


@admin.register(CourierLocation)
class CourierLocationAdmin(GISModelAdmin):  # type: ignore[type-arg]
    list_display = ["courier", "updated_at"]
