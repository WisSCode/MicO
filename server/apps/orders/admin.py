from django.contrib import admin

from apps.orders.models import Checkout, Order, OrderItem, OrderStatusChange


class OrderItemInline(admin.TabularInline):  # type: ignore[type-arg]
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ["product_name", "unit_price", "quantity", "line_total", "notes"]


class OrderStatusChangeInline(admin.TabularInline):  # type: ignore[type-arg]
    model = OrderStatusChange
    extra = 0
    can_delete = False
    readonly_fields = ["from_status", "to_status", "actor", "note", "created_at"]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ["id", "merchant", "customer", "status", "total", "courier", "created_at"]
    list_filter = ["status", "payment_method", "merchant"]
    search_fields = ["id", "customer__email", "merchant__name"]
    # El estado solo cambia mediante transition_order (reglas y auditoría), no desde el admin
    readonly_fields = ["status", "subtotal", "delivery_fee", "total", "checkout", "courier"]
    inlines = [OrderItemInline, OrderStatusChangeInline]


@admin.register(Checkout)
class CheckoutAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ["id", "customer", "payment_method", "total", "created_at"]
