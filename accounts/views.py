from django.views.generic import TemplateView

from .mixins import RoleRequiredMixin
from .models import Role


class DashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = (Role.OWNER, Role.AGRONOMIST)
    template_name = "accounts/dashboard.html"
