from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from accounts.mixins import OwnerRequiredMixin
from orchard.views import FormPageMixin, ProtectedDeleteView

from . import services
from .forms import ExpenseFilterForm, ExpenseForm, SaleFilterForm, SaleForm
from .models import Expense, Sale

# OwnerRequiredMixin стоїть першим, тому його allowed_roles (лише owner)
# перекриває ролі зі спільних FormPageMixin і ProtectedDeleteView.


class SetCreatedByMixin:
    """Автор запису — поточний користувач; при редагуванні не змінюється."""

    def form_valid(self, form):
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        return super().form_valid(form)


class HtmxTableMixin:
    """HTMX-запит від фільтра отримує лише шаблон таблиці."""

    partial_template_name = ""

    def get_template_names(self):
        if self.request.headers.get("HX-Request"):
            return [self.partial_template_name]
        return [self.template_name]


# --- Витрати --------------------------------------------------------------


class ExpenseListView(OwnerRequiredMixin, HtmxTableMixin, ListView):
    template_name = "finance/expense_list.html"
    partial_template_name = "finance/partials/expense_table.html"
    context_object_name = "expenses"

    def get_queryset(self):
        self.filter_form = ExpenseFilterForm(self.request.GET or None)
        data = self.filter_form.cleaned_data if self.filter_form.is_valid() else {}
        return services.filter_expenses(
            category=data.get("category"),
            date_from=data.get("date_from"),
            date_to=data.get("date_to"),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        context["total"] = services.expense_total(self.object_list)
        return context


class ExpenseCreateView(OwnerRequiredMixin, SetCreatedByMixin, FormPageMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    success_url = reverse_lazy("finance:expense_list")
    page_title = "Нова витрата"
    success_message = "Витрату додано."


class ExpenseUpdateView(OwnerRequiredMixin, FormPageMixin, UpdateView):
    model = Expense
    form_class = ExpenseForm
    success_url = reverse_lazy("finance:expense_list")
    page_title = "Редагування витрати"


class ExpenseDeleteView(OwnerRequiredMixin, ProtectedDeleteView):
    model = Expense
    success_url = reverse_lazy("finance:expense_list")


# --- Реалізація -----------------------------------------------------------


class SaleListView(OwnerRequiredMixin, HtmxTableMixin, ListView):
    template_name = "finance/sale_list.html"
    partial_template_name = "finance/partials/sale_table.html"
    context_object_name = "sales"

    def get_queryset(self):
        self.filter_form = SaleFilterForm(self.request.GET or None)
        data = self.filter_form.cleaned_data if self.filter_form.is_valid() else {}
        return services.filter_sales(date_from=data.get("date_from"), date_to=data.get("date_to"))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        context["totals"] = services.sales_totals(self.object_list)
        return context


class SaleCreateView(OwnerRequiredMixin, SetCreatedByMixin, FormPageMixin, CreateView):
    model = Sale
    form_class = SaleForm
    success_url = reverse_lazy("finance:sale_list")
    page_title = "Новий продаж"
    success_message = "Продаж додано."


class SaleUpdateView(OwnerRequiredMixin, FormPageMixin, UpdateView):
    model = Sale
    form_class = SaleForm
    success_url = reverse_lazy("finance:sale_list")
    page_title = "Редагування продажу"


class SaleDeleteView(OwnerRequiredMixin, ProtectedDeleteView):
    model = Sale
    success_url = reverse_lazy("finance:sale_list")
