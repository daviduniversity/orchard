from django import forms

from orchard.forms import StyledFormMixin
from treatments.forms import DateInput

from .models import Expense, ExpenseCategory, Sale


class ExpenseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["date", "category", "amount", "description"]
        widgets = {"date": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["amount"].widget.attrs.update({"min": "0.01", "step": "0.01"})


class SaleForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Sale
        fields = ["date", "variety", "weight_kg", "price_per_kg", "buyer"]
        widgets = {"date": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["weight_kg"].widget.attrs.update({"min": "0.01", "step": "0.01"})
        self.fields["price_per_kg"].widget.attrs.update({"min": "0", "step": "0.01"})


class ExpenseFilterForm(StyledFormMixin, forms.Form):
    category = forms.ChoiceField(
        label="Категорія",
        required=False,
        choices=[("", "Усі категорії"), *ExpenseCategory.choices],
    )
    date_from = forms.DateField(label="Дата від", required=False, widget=DateInput())
    date_to = forms.DateField(label="Дата до", required=False, widget=DateInput())


class SaleFilterForm(StyledFormMixin, forms.Form):
    date_from = forms.DateField(label="Дата від", required=False, widget=DateInput())
    date_to = forms.DateField(label="Дата до", required=False, widget=DateInput())
