from django.contrib import admin

from .models import Planting, Plot, Variety


@admin.register(Variety)
class VarietyAdmin(admin.ModelAdmin):
    list_display = ("name", "culture", "ripening_period")
    list_filter = ("culture",)
    search_fields = ("name",)


@admin.register(Plot)
class PlotAdmin(admin.ModelAdmin):
    list_display = ("name", "area_ha")
    search_fields = ("name",)


@admin.register(Planting)
class PlantingAdmin(admin.ModelAdmin):
    list_display = ("plot", "variety", "rootstock", "planting_year", "tree_count")
    list_filter = ("plot", "variety__culture")
    search_fields = ("variety__name", "plot__name", "rootstock")
    list_select_related = ("plot", "variety")
