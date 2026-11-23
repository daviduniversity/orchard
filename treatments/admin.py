from django.contrib import admin

from .models import Product, Treatment


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "unit", "waiting_period_days")
    list_filter = ("kind",)
    search_fields = ("name",)


@admin.register(Treatment)
class TreatmentAdmin(admin.ModelAdmin):
    list_display = ("date", "planting", "product", "dose", "created_by")
    list_filter = ("product", "planting__plot")
    search_fields = ("product__name", "planting__variety__name", "planting__plot__name")
    date_hierarchy = "date"
    list_select_related = ("planting__plot", "planting__variety", "product", "created_by")

