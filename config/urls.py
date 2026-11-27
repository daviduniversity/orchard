from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Orchard: адміністрування"
admin.site.site_title = "Orchard"
admin.site.index_title = "Керування даними"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("orchard/", include("orchard.urls")),
    path("treatments/", include("treatments.urls")),
    path("harvest/", include("harvest.urls")),
    path("finance/", include("finance.urls")),
    path("reports/", include("reports.urls")),
    path("", include("accounts.urls")),
]
