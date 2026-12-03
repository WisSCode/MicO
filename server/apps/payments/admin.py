from django.contrib import admin

from apps.payments.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ["checkout", "provider", "status", "amount", "refunded_amount"]
    list_filter = ["status", "provider"]
    readonly_fields = ["checkout", "provider", "reference", "amount", "refunded_amount"]
