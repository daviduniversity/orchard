from django import forms
from django.utils import timezone

from orchard.forms import StyledFormMixin
from orchard.models import Planting
from treatments.forms import DateInput

from .models import Harvest, Worker


def planting_queryset():
    return Planting.objects.select_related("plot", "variety")


class WorkerForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Worker
        fields = ["full_name", "phone", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Для чекбокса не потрібен клас текстового поля.
        self.fields["is_active"].widget.attrs["class"] = "h-4 w-4"


class HarvestForm(StyledFormMixin, forms.ModelForm):
    """Форма збору. Правило періоду очікування перевіряє services.register_harvest."""

    class Meta:
        model = Harvest
        fields = ["date", "planting", "worker", "weight_kg", "rate_per_kg", "notes"]
        widgets = {"date": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date"].widget.attrs["max"] = timezone.localdate().isoformat()
        self.fields["planting"].queryset = planting_queryset()
        # Для нового збору — лише активні працівники; при редагуванні лишаємо поточного.
        workers = Worker.objects.filter(is_active=True)
        if self.instance.worker_id:
            workers = Worker.objects.filter(is_active=True) | Worker.objects.filter(
                pk=self.instance.worker_id
            )
        self.fields["worker"].queryset = workers.distinct()
        self.fields["weight_kg"].widget.attrs.update({"min": "0.01", "step": "0.01"})
        self.fields["rate_per_kg"].widget.attrs.update({"min": "0", "step": "0.01"})


class HarvestFilterForm(StyledFormMixin, forms.Form):
    planting = forms.ModelChoiceField(
        label="Насадження",
        required=False,
        queryset=planting_queryset(),
        empty_label="Усі насадження",
    )
    worker = forms.ModelChoiceField(
        label="Працівник",
        required=False,
        queryset=Worker.objects.all(),
        empty_label="Усі працівники",
    )
    date_from = forms.DateField(label="Дата від", required=False, widget=DateInput())
    date_to = forms.DateField(label="Дата до", required=False, widget=DateInput())


class PayoutPeriodForm(StyledFormMixin, forms.Form):
    date_from = forms.DateField(label="Від", widget=DateInput())
    date_to = forms.DateField(label="До", widget=DateInput())

    def clean(self):
        cleaned = super().clean()
        date_from, date_to = cleaned.get("date_from"), cleaned.get("date_to")
        if date_from and date_to and date_from > date_to:
            raise forms.ValidationError("Дата «від» не може бути пізнішою за дату «до».")
        return cleaned
