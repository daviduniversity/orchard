from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("harvest/", views.HarvestReportView.as_view(), name="harvest"),
    path("payouts/", views.PayoutsReportView.as_view(), name="payouts"),
    path("profitability/", views.ProfitabilityReportView.as_view(), name="profitability"),
]
