from django.contrib import messages
from django.http import HttpResponseRedirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from accounts.mixins import RoleRequiredMixin
from accounts.models import Role
from treatments.services import attach_harvest_status

from . import services
from .forms import PlantingFilterForm, PlantingForm, PlotForm, VarietyForm
from .models import Planting, Plot, Variety


class OrchardAccessMixin(RoleRequiredMixin):
    allowed_roles = (Role.OWNER, Role.AGRONOMIST)


class FormPageMixin(OrchardAccessMixin):
    """Спільний шаблон форми додавання/редагування і повідомлення про успіх."""

    template_name = "orchard/form.html"
    success_message = "Зміни збережено."
    page_title = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = self.page_title
        context["cancel_url"] = self.success_url
        return context

    def form_valid(self, form):
        messages.success(self.request, self.success_message)
        return super().form_valid(form)


class ProtectedDeleteView(OrchardAccessMixin, DeleteView):
    """Видалення з поясненням замість помилки 500, якщо запис використовується."""

    template_name = "orchard/confirm_delete.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cancel_url"] = self.success_url
        return context

    def form_valid(self, form):
        deleted, error = services.delete_object(self.object)
        if deleted:
            messages.success(self.request, f"Запис «{self.object}» видалено.")
        else:
            messages.error(self.request, error)
        return HttpResponseRedirect(self.get_success_url())


# --- Сорти ----------------------------------------------------------------


class VarietyListView(OrchardAccessMixin, ListView):
    model = Variety
    template_name = "orchard/variety_list.html"


class VarietyCreateView(FormPageMixin, CreateView):
    model = Variety
    form_class = VarietyForm
    success_url = reverse_lazy("orchard:variety_list")
    page_title = "Новий сорт"
    success_message = "Сорт додано."


class VarietyUpdateView(FormPageMixin, UpdateView):
    model = Variety
    form_class = VarietyForm
    success_url = reverse_lazy("orchard:variety_list")
    page_title = "Редагування сорту"


class VarietyDeleteView(ProtectedDeleteView):
    model = Variety
    success_url = reverse_lazy("orchard:variety_list")


# --- Ділянки --------------------------------------------------------------


class PlotListView(OrchardAccessMixin, ListView):
    model = Plot
    template_name = "orchard/plot_list.html"


class PlotDetailView(OrchardAccessMixin, DetailView):
    model = Plot
    template_name = "orchard/plot_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        plantings = services.plot_plantings(self.object)
        context["plantings"] = attach_harvest_status(plantings)
        context["total_trees"] = services.total_trees(plantings)
        return context


class PlotCreateView(FormPageMixin, CreateView):
    model = Plot
    form_class = PlotForm
    success_url = reverse_lazy("orchard:plot_list")
    page_title = "Нова ділянка"
    success_message = "Ділянку додано."


class PlotUpdateView(FormPageMixin, UpdateView):
    model = Plot
    form_class = PlotForm
    success_url = reverse_lazy("orchard:plot_list")
    page_title = "Редагування ділянки"


class PlotDeleteView(ProtectedDeleteView):
    model = Plot
    success_url = reverse_lazy("orchard:plot_list")


# --- Насадження -----------------------------------------------------------


class PlantingListView(OrchardAccessMixin, ListView):
    template_name = "orchard/planting_list.html"
    context_object_name = "plantings"

    def get_queryset(self):
        self.filter_form = PlantingFilterForm(self.request.GET or None)
        data = self.filter_form.cleaned_data if self.filter_form.is_valid() else {}
        return services.filter_plantings(culture=data.get("culture"), plot=data.get("plot"))

    def get_template_names(self):
        # HTMX-запит від фільтра: повертаємо лише таблицю.
        if self.request.headers.get("HX-Request"):
            return ["orchard/partials/planting_table.html"]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        context["total_trees"] = services.total_trees(self.object_list)
        context["plantings"] = attach_harvest_status(self.object_list)
        return context


class PlantingCreateView(FormPageMixin, CreateView):
    model = Planting
    form_class = PlantingForm
    success_url = reverse_lazy("orchard:planting_list")
    page_title = "Нове насадження"
    success_message = "Насадження додано."


class PlantingUpdateView(FormPageMixin, UpdateView):
    model = Planting
    form_class = PlantingForm
    success_url = reverse_lazy("orchard:planting_list")
    page_title = "Редагування насадження"


class PlantingDeleteView(ProtectedDeleteView):
    model = Planting
    success_url = reverse_lazy("orchard:planting_list")
