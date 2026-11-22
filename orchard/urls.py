from django.urls import path

from . import views

app_name = "orchard"

urlpatterns = [
    path("plantings/", views.PlantingListView.as_view(), name="planting_list"),
    path("plantings/add/", views.PlantingCreateView.as_view(), name="planting_create"),
    path("plantings/<int:pk>/edit/", views.PlantingUpdateView.as_view(), name="planting_update"),
    path("plantings/<int:pk>/delete/", views.PlantingDeleteView.as_view(), name="planting_delete"),
    path("varieties/", views.VarietyListView.as_view(), name="variety_list"),
    path("varieties/add/", views.VarietyCreateView.as_view(), name="variety_create"),
    path("varieties/<int:pk>/edit/", views.VarietyUpdateView.as_view(), name="variety_update"),
    path("varieties/<int:pk>/delete/", views.VarietyDeleteView.as_view(), name="variety_delete"),
    path("plots/", views.PlotListView.as_view(), name="plot_list"),
    path("plots/add/", views.PlotCreateView.as_view(), name="plot_create"),
    path("plots/<int:pk>/", views.PlotDetailView.as_view(), name="plot_detail"),
    path("plots/<int:pk>/edit/", views.PlotUpdateView.as_view(), name="plot_update"),
    path("plots/<int:pk>/delete/", views.PlotDeleteView.as_view(), name="plot_delete"),
]
