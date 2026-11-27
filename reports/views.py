from django.http import HttpResponse
from django.utils import timezone
from django.views.generic import TemplateView

from accounts.mixins import OwnerRequiredMixin
from harvest.forms import PayoutPeriodForm
from harvest.services import payouts_for_period

from . import services
from .forms import YearForm


def csv_response(content, filename):
    response = HttpResponse(content.encode("utf-8"), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


class ReportView(OwnerRequiredMixin, TemplateView):
    """Звіт: сторінка або, з параметром ?export=csv, CSV-файл з тими самими даними.

    get_csv повертає (вміст, ім'я файлу) або None, якщо параметри звіту некоректні
    (тоді показується сторінка з помилками).
    """

    def params(self):
        """GET-параметри звіту без службового export."""
        params = self.request.GET.copy()
        params.pop("export", None)
        return params

    def get(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        if request.GET.get("export") == "csv":
            result = self.get_csv(context)
            if result is not None:
                return csv_response(*result)
        return self.render_to_response(context)

    def get_csv(self, context):
        raise NotImplementedError


class HarvestReportView(ReportView):
    template_name = "reports/harvest.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["report"] = services.harvest_by_variety_year()
        return context

    def get_csv(self, context):
        return services.harvest_by_variety_year_csv(context["report"]), "urozhai_za_sortamy.csv"


class PayoutsReportView(ReportView):
    template_name = "reports/payouts.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.params()
        if params:
            form = PayoutPeriodForm(params)
        else:
            # Без параметрів — з 1 січня поточного року до сьогодні.
            today = timezone.localdate()
            form = PayoutPeriodForm({"date_from": today.replace(month=1, day=1), "date_to": today})
        context["form"] = form
        if form.is_valid():
            context["rows"], context["total"] = payouts_for_period(
                form.cleaned_data["date_from"], form.cleaned_data["date_to"]
            )
        return context

    def get_csv(self, context):
        form = context["form"]
        if not form.is_valid():
            return None
        filename = (
            f"vyplaty_{form.cleaned_data['date_from']:%Y-%m-%d}_"
            f"{form.cleaned_data['date_to']:%Y-%m-%d}.csv"
        )
        return services.payouts_csv(context["rows"], context["total"]), filename


class ProfitabilityReportView(ReportView):
    template_name = "reports/profitability.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.params()
        form = YearForm(params if params else {"year": timezone.localdate().year})
        context["form"] = form
        if form.is_valid():
            context["report"] = services.profitability_by_variety(form.cleaned_data["year"])
        return context

    def get_csv(self, context):
        if "report" not in context:
            return None
        report = context["report"]
        return services.profitability_csv(report), f"prybutkovist_{report['year']}.csv"
