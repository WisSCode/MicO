from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from apps.merchants.models import BusinessHours, Merchant


class BusinessHoursInline(admin.TabularInline):  # type: ignore[type-arg]
    model = BusinessHours
    extra = 0


@admin.register(Merchant)
class MerchantAdmin(GISModelAdmin):  # type: ignore[type-arg]
    list_display = ["name", "owner", "approval_status", "is_open", "delivery_fee"]
    list_filter = ["approval_status", "is_open"]
    search_fields = ["name", "owner__email"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [BusinessHoursInline]
    actions = ["approve"]

    @admin.action(description="Aprobar comercios seleccionados")
    def approve(self, request, queryset):  # type: ignore[no-untyped-def]
        queryset.update(approval_status="approved")
