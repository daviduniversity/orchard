from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.formats import number_format

from orchard.models import Planting


def validate_not_future(value):
    """Дата не може бути пізнішою за сьогоднішню (за часовим поясом проєкту)."""
    if value > timezone.localdate():
        raise ValidationError("Дата не може бути в майбутньому.")


class ProductKind(models.TextChoices):
    FUNGICIDE = "fungicide", "Фунгіцид"
    INSECTICIDE = "insecticide", "Інсектицид"
    HERBICIDE = "herbicide", "Гербіцид"
    FERTILIZER = "fertilizer", "Добриво"
    OTHER = "other", "Інше"


class Unit(models.TextChoices):
    LITER = "l", "л"
    MILLILITER = "ml", "мл"
    KILOGRAM = "kg", "кг"
    GRAM = "g", "г"


class Product(models.Model):
    name = models.CharField("назва", max_length=100, unique=True)
    kind = models.CharField("тип", max_length=20, choices=ProductKind.choices)
    unit = models.CharField("одиниця виміру", max_length=2, choices=Unit.choices)
    waiting_period_days = models.PositiveSmallIntegerField(
        "період очікування, днів",
        validators=[MinValueValidator(0)],
        help_text="Скільки днів після обробки не можна збирати врожай. 0, якщо обмеження немає.",
    )
    notes = models.TextField("примітки", blank=True)

    class Meta:
        verbose_name = "препарат"
        verbose_name_plural = "препарати"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(waiting_period_days__gte=0),
                name="product_waiting_period_non_negative",
                violation_error_message="Період очікування не може бути від'ємним.",
            ),
        ]

    def __str__(self):
        return self.name


class Treatment(models.Model):
    date = models.DateField("дата", validators=[validate_not_future])
    planting = models.ForeignKey(
        Planting,
        on_delete=models.PROTECT,
        related_name="treatments",
        verbose_name="насадження",
    )
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="treatments", verbose_name="препарат"
    )
    dose = models.DecimalField(
        "доза",
        max_digits=10,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
        help_text="В одиницях виміру препарату на все насадження.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="treatments",
        verbose_name="хто записав",
    )
    notes = models.TextField("примітки", blank=True)

    class Meta:
        verbose_name = "обробка"
        verbose_name_plural = "обробки"
        ordering = ["-date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(dose__gt=0),
                name="treatment_dose_positive",
                violation_error_message="Доза має бути більшою за нуль.",
            ),
        ]

    def __str__(self):
        return f"{self.date:%d.%m.%Y}: {self.product} — {self.planting}"

    @property
    def dose_display(self):
        """Доза з одиницею без зайвих нулів, наприклад «640,5 г» або «3 л»."""
        value = self.dose.normalize()
        if value == value.to_integral_value():
            value = value.quantize(Decimal(1))
        return f"{number_format(value)} {self.product.get_unit_display()}"
