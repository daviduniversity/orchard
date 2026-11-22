from django import forms

from .models import MIN_PLANTING_YEAR, Culture, Planting, Plot, Variety, current_year

INPUT_CLASS = (
    "w-full rounded border border-gray-300 px-3 py-2 "
    "focus:outline-none focus:ring-2 focus:ring-green-600"
)


class StyledFormMixin:
    """Додає Tailwind-класи до всіх полів форми."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", INPUT_CLASS)
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs.setdefault("rows", 3)


class VarietyForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Variety
        fields = ["name", "culture", "ripening_period", "notes"]


class PlotForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Plot
        fields = ["name", "area_ha", "description"]


class PlantingForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Planting
        fields = ["plot", "variety", "rootstock", "planting_year", "tree_count", "notes"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["planting_year"].widget.attrs.update(
            {"min": MIN_PLANTING_YEAR, "max": current_year()}
        )
        self.fields["tree_count"].widget.attrs["min"] = 1


class PlantingFilterForm(StyledFormMixin, forms.Form):
    culture = forms.ChoiceField(
        label="Культура", required=False, choices=[("", "Усі культури"), *Culture.choices]
    )
    plot = forms.ModelChoiceField(
        label="Ділянка", required=False, queryset=Plot.objects.all(), empty_label="Усі ділянки"
    )
