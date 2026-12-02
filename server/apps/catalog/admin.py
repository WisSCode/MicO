from django.contrib import admin

from apps.catalog.models import Category, Option, OptionGroup, Product


class OptionInline(admin.TabularInline):  # type: ignore[type-arg]
    model = Option
    extra = 0


@admin.register(OptionGroup)
class OptionGroupAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ["name", "product", "min_select", "max_select"]
    inlines = [OptionInline]


class OptionGroupInline(admin.TabularInline):  # type: ignore[type-arg]
    model = OptionGroup
    extra = 0
    show_change_link = True


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ["name", "merchant", "category", "price", "is_available"]
    list_filter = ["is_available", "merchant"]
    search_fields = ["name", "merchant__name"]
    inlines = [OptionGroupInline]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ["name", "merchant", "position"]
    list_filter = ["merchant"]
