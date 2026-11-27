from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from orchard.models import Planting
from treatments.models import validate_not_future

CENT = Decimal("0.01")


class Worker(models.Model):
    full_name = models.CharField("ПІБ", max_length=150)
    phone = models.CharField("телефон", max_length=30, blank=True)
    is_active = models.BooleanField(
        "активний",
        default=True,
        help_text="Неактивних працівників не можна вибрати для нового збору.",
    )

    class Meta:
        verbose_name = "працівник"
        verbose_name_plural = "працівники"
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name


class Harvest(models.Model):
    date = models.DateField("дата", validators=[validate_not_future])
    planting = models.ForeignKey(
        Planting, on_delete=models.PROTECT, related_name="harvests", verbose_name="насадження"
    )
    worker = models.ForeignKey(
        Worker, on_delete=models.PROTECT, related_name="harvests", verbose_name="працівник"
    )
    weight_kg = models.DecimalField(
        "вага, кг",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(CENT)],
    )
    rate_per_kg = models.DecimalField(
        "ставка за кг, грн",
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="harvests",
        verbose_name="хто записав",
    )
    notes = models.TextField("примітки", blank=True)

    class Meta:
        verbose_name = "збір"
        verbose_name_plural = "збори"
        ordering = ["-date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(weight_kg__gt=0),
                name="harvest_weight_positive",
                violation_error_message="Вага має бути більшою за нуль.",
            ),
            models.CheckConstraint(
                condition=models.Q(rate_per_kg__gte=0),
                name="harvest_rate_non_negative",
                violation_error_message="Ставка за кг не може бути від'ємною.",
            ),
        ]

    def __str__(self):
        return f"{self.date:%d.%m.%Y}: {self.planting} — {self.worker}, {self.weight_kg} кг"

    @property
    def amount(self):
        """Сума до виплати за збір: вага × ставка, округлена до копійок."""
        return (Decimal(self.weight_kg) * Decimal(self.rate_per_kg)).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
