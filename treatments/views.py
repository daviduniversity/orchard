from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from orchard.views import FormPageMixin, OrchardAccessMixin, ProtectedDeleteView

from . import services
from .forms import ProductForm, TreatmentFilterForm, TreatmentForm
from .models import Product, Treatment

# --- Препарати ------------------------------------------------------------


class ProductListView(OrchardAccessMixin, ListView):
    model = Product
    template_name = "treatments/product_list.html"


class ProductCreateView(FormPageMixin, CreateView):
    model = Product
    form_class = ProductForm
    success_url = reverse_lazy("treatments:product_list")
    page_title = "Новий препарат"
    success_message = "Препарат додано."


class ProductUpdateView(FormPageMixin, UpdateView):
    model = Product
    form_class = ProductForm
    success_url = reverse_lazy("treatments:product_list")
    page_title = "Редагування препарату"


class ProductDeleteView(ProtectedDeleteView):
    model = Product
    success_url = reverse_lazy("treatments:product_list")


# --- Обробки --------------------------------------------------------------


class TreatmentListView(OrchardAccessMixin, ListView):
    template_name = "treatments/treatment_list.html"
    context_object_name = "treatments"

    def get_queryset(self):
        self.filter_form = TreatmentFilterForm(self.request.GET or None)
        data = self.filter_form.cleaned_data if self.filter_form.is_valid() else {}
        return services.filter_treatments(
            plot=data.get("plot"),
            product=data.get("product"),
            date_from=data.get("date_from"),
            date_to=data.get("date_to"),
        )

    def get_template_names(self):
        # HTMX-запит від фільтра: повертаємо лише таблицю.
        if self.request.headers.get("HX-Request"):
            return ["treatments/partials/treatment_table.html"]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        return context


class TreatmentCreateView(FormPageMixin, CreateView):
    model = Treatment
    form_class = TreatmentForm
    success_url = reverse_lazy("treatments:treatment_list")
    page_title = "Нова обробка"
    success_message = "Обробку додано."

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class TreatmentUpdateView(FormPageMixin, UpdateView):
    model = Treatment
    form_class = TreatmentForm
    success_url = reverse_lazy("treatments:treatment_list")
    page_title = "Редагування обробки"


class TreatmentDeleteView(ProtectedDeleteView):
    model = Treatment
    success_url = reverse_lazy("treatments:treatment_list")
