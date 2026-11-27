from django import forms

from orchard.forms import StyledFormMixin

from .services import available_years


class YearForm(StyledFormMixin, forms.Form):
    year = forms.TypedChoiceField(label="Рік", coerce=int)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["year"].choices = [(year, year) for year in available_years()]
