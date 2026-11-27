from django.urls import path

from . import views

app_name = "harvest"

urlpatterns = [
    path("journal/", views.HarvestListView.as_view(), name="harvest_list"),
    path("journal/add/", views.HarvestCreateView.as_view(), name="harvest_create"),
    path("journal/<int:pk>/edit/", views.HarvestUpdateView.as_view(), name="harvest_update"),
    path("journal/<int:pk>/delete/", views.HarvestDeleteView.as_view(), name="harvest_delete"),
    path("workers/", views.WorkerListView.as_view(), name="worker_list"),
    path("workers/add/", views.WorkerCreateView.as_view(), name="worker_create"),
    path("workers/<int:pk>/edit/", views.WorkerUpdateView.as_view(), name="worker_update"),
    path("workers/<int:pk>/delete/", views.WorkerDeleteView.as_view(), name="worker_delete"),
    path("payouts/", views.PayoutsView.as_view(), name="payouts"),
]
