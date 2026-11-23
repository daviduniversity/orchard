from django.urls import path

from . import views

app_name = "treatments"

urlpatterns = [
    path("journal/", views.TreatmentListView.as_view(), name="treatment_list"),
    path("journal/add/", views.TreatmentCreateView.as_view(), name="treatment_create"),
    path("journal/<int:pk>/edit/", views.TreatmentUpdateView.as_view(), name="treatment_update"),
    path("journal/<int:pk>/delete/", views.TreatmentDeleteView.as_view(), name="treatment_delete"),
    path("products/", views.ProductListView.as_view(), name="product_list"),
    path("products/add/", views.ProductCreateView.as_view(), name="product_create"),
    path("products/<int:pk>/edit/", views.ProductUpdateView.as_view(), name="product_update"),
    path("products/<int:pk>/delete/", views.ProductDeleteView.as_view(), name="product_delete"),
]
