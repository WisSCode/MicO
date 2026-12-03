from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.accounts.models import CourierProfile, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):  # type: ignore[type-arg]
    ordering = ["email"]
    list_display = ["email", "full_name", "role", "is_active", "created_at"]
    list_filter = ["role", "is_active", "is_staff"]
    search_fields = ["email", "full_name", "phone"]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Datos personales", {"fields": ("full_name", "phone", "avatar", "role")}),
        (
            "Permisos",
            {
                "fields": (
                    "is_active",
                    "email_pending",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Fechas", {"fields": ("last_login",)}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "role", "password1", "password2")}),
    )


@admin.register(CourierProfile)
class CourierProfileAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ["user", "approval_status", "availability", "vehicle_type"]
    list_filter = ["approval_status", "availability", "vehicle_type"]
    search_fields = ["user__email", "user__full_name"]
    actions = ["approve"]

    @admin.action(description="Aprobar repartidores seleccionados")
    def approve(self, request, queryset):  # type: ignore[no-untyped-def]
        queryset.update(approval_status="approved")
