from django.views.generic import TemplateView

from reports.services import dashboard_stats, finance_stats

from .mixins import RoleRequiredMixin
from .models import Role


class DashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = (Role.OWNER, Role.AGRONOMIST)
    template_name = "accounts/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        stats = dashboard_stats()
        context["stats"] = stats
        # Фінансові показники рахуються і передаються лише власнику.
        if self.request.user.role == Role.OWNER:
            context["finance"] = finance_stats(stats["year"])
        return context
