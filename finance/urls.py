from django.urls import path

from . import views

app_name = "finance"

urlpatterns = [
    path("expenses/", views.ExpenseListView.as_view(), name="expense_list"),
    path("expenses/add/", views.ExpenseCreateView.as_view(), name="expense_create"),
    path("expenses/<int:pk>/edit/", views.ExpenseUpdateView.as_view(), name="expense_update"),
    path("expenses/<int:pk>/delete/", views.ExpenseDeleteView.as_view(), name="expense_delete"),
    path("sales/", views.SaleListView.as_view(), name="sale_list"),
    path("sales/add/", views.SaleCreateView.as_view(), name="sale_create"),
    path("sales/<int:pk>/edit/", views.SaleUpdateView.as_view(), name="sale_update"),
    path("sales/<int:pk>/delete/", views.SaleDeleteView.as_view(), name="sale_delete"),
]
