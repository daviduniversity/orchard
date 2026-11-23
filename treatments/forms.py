from django import forms
from django.utils import timezone

from orchard.forms import StyledFormMixin
from orchard.models import Plot

from .models import Product, Treatment


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class ProductForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "kind", "unit", "waiting_period_days", "notes"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["waiting_period_days"].widget.attrs["min"] = 0


class TreatmentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Treatment
        fields = ["date", "planting", "product", "dose", "notes"]
        widgets = {"date": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date"].widget.attrs["max"] = timezone.localdate().isoformat()
        self.fields["planting"].queryset = self.fields["planting"].queryset.select_related(
            "plot", "variety"
        )
        self.fields["dose"].widget.attrs.update({"min": "0.001", "step": "any"})


class TreatmentFilterForm(StyledFormMixin, forms.Form):
    plot = forms.ModelChoiceField(
        label="Ділянка", required=False, queryset=Plot.objects.all(), empty_label="Усі ділянки"
    )
    product = forms.ModelChoiceField(
        label="Препарат",
        required=False,
        queryset=Product.objects.all(),
        empty_label="Усі препарати",
    )
    date_from = forms.DateField(label="Дата від", required=False, widget=DateInput())
    date_to = forms.DateField(label="Дата до", required=False, widget=DateInput())
