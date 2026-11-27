from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpResponseRedirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, ListView, TemplateView, UpdateView

from orchard.views import FormPageMixin, OrchardAccessMixin, ProtectedDeleteView

from . import services
from .forms import HarvestFilterForm, HarvestForm, PayoutPeriodForm, WorkerForm
from .models import Harvest, Worker

# --- Працівники -----------------------------------------------------------


class WorkerListView(OrchardAccessMixin, ListView):
    model = Worker
    template_name = "harvest/worker_list.html"


class WorkerCreateView(FormPageMixin, CreateView):
    model = Worker
    form_class = WorkerForm
    success_url = reverse_lazy("harvest:worker_list")
    page_title = "Новий працівник"
    success_message = "Працівника додано."


class WorkerUpdateView(FormPageMixin, UpdateView):
    model = Worker
    form_class = WorkerForm
    success_url = reverse_lazy("harvest:worker_list")
    page_title = "Редагування працівника"


class WorkerDeleteView(ProtectedDeleteView):
    model = Worker
    success_url = reverse_lazy("harvest:worker_list")


# --- Журнал збору ---------------------------------------------------------


class HarvestListView(OrchardAccessMixin, ListView):
    template_name = "harvest/harvest_list.html"
    context_object_name = "harvests"

    def get_queryset(self):
        self.filter_form = HarvestFilterForm(self.request.GET or None)
        data = self.filter_form.cleaned_data if self.filter_form.is_valid() else {}
        return services.filter_harvests(
            planting=data.get("planting"),
            worker=data.get("worker"),
            date_from=data.get("date_from"),
            date_to=data.get("date_to"),
        )

    def get_template_names(self):
        # HTMX-запит від фільтра: повертаємо лише таблицю.
        if self.request.headers.get("HX-Request"):
            return ["harvest/partials/harvest_table.html"]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        context["totals"] = services.totals(self.object_list)
        return context


class HarvestSaveMixin(FormPageMixin):
    """Зберігає збір через services.register_harvest, а не form.save().

    Якщо сервіс відхиляє збір (період очікування), помилка показується у формі.
    """

    model = Harvest
    form_class = HarvestForm
    success_url = reverse_lazy("harvest:harvest_list")

    def form_valid(self, form):
        try:
            self.object = services.register_harvest(
                **form.cleaned_data,
                created_by=self.request.user,
                harvest=self.object,
            )
        except ValidationError as exc:
            form.add_error(None, exc.messages)
            return self.form_invalid(form)
        messages.success(self.request, self.success_message)
        return HttpResponseRedirect(self.get_success_url())


class HarvestCreateView(HarvestSaveMixin, CreateView):
    page_title = "Новий збір"
    success_message = "Збір додано."


class HarvestUpdateView(HarvestSaveMixin, UpdateView):
    page_title = "Редагування збору"


class HarvestDeleteView(ProtectedDeleteView):
    model = Harvest
    success_url = reverse_lazy("harvest:harvest_list")


# --- Виплати --------------------------------------------------------------


class PayoutsView(OrchardAccessMixin, TemplateView):
    template_name = "harvest/payouts.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.GET:
            form = PayoutPeriodForm(self.request.GET)
        else:
            # Без параметрів показуємо поточний місяць до сьогодні.
            today = timezone.localdate()
            form = PayoutPeriodForm({"date_from": today.replace(day=1), "date_to": today})
        context["form"] = form
        if form.is_valid():
            rows, total = services.payouts_for_period(
                form.cleaned_data["date_from"], form.cleaned_data["date_to"]
            )
            context["rows"] = rows
            context["total"] = total
        return context
