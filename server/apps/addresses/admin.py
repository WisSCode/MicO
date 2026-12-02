from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from apps.addresses.models import Address


@admin.register(Address)
class AddressAdmin(GISModelAdmin):  # type: ignore[type-arg]
    list_display = ["label", "user", "line", "is_default"]
    search_fields = ["user__email", "line"]
