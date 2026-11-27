from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from orchard.models import Variety

CENT = Decimal("0.01")


class ExpenseCategory(models.TextChoices):
    FERTILIZERS = "fertilizers", "Добрива"
    CHEMICALS = "chemicals", "Засоби захисту рослин"
    FUEL = "fuel", "Пальне"
    EQUIPMENT = "equipment", "Техніка й обладнання"
    LABOR = "labor", "Оплата праці"
    OTHER = "other", "Інше"


class Expense(models.Model):
    date = models.DateField("дата")
    category = models.CharField("категорія", max_length=20, choices=ExpenseCategory.choices)
    amount = models.DecimalField(
        "сума, грн",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(CENT)],
    )
    description = models.CharField("опис", max_length=255)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="expenses",
        verbose_name="хто записав",
    )

    class Meta:
        verbose_name = "витрата"
        verbose_name_plural = "витрати"
        ordering = ["-date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="expense_amount_positive",
                violation_error_message="Сума має бути більшою за нуль.",
            ),
        ]

    def __str__(self):
        return f"{self.date:%d.%m.%Y}: {self.get_category_display()} — {self.amount} грн"


class Sale(models.Model):
    date = models.DateField("дата")
    variety = models.ForeignKey(
        Variety, on_delete=models.PROTECT, related_name="sales", verbose_name="сорт"
    )
    weight_kg = models.DecimalField(
        "вага, кг",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(CENT)],
    )
    price_per_kg = models.DecimalField(
        "ціна за кг, грн",
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    buyer = models.CharField("покупець", max_length=150, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sales",
        verbose_name="хто записав",
    )

    class Meta:
        verbose_name = "реалізація"
        verbose_name_plural = "реалізації"
        ordering = ["-date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(weight_kg__gt=0),
                name="sale_weight_positive",
                violation_error_message="Вага має бути більшою за нуль.",
            ),
            models.CheckConstraint(
                condition=models.Q(price_per_kg__gte=0),
                name="sale_price_non_negative",
                violation_error_message="Ціна за кг не може бути від'ємною.",
            ),
        ]

    def __str__(self):
        return f"{self.date:%d.%m.%Y}: {self.variety} — {self.weight_kg} кг"

    @property
    def revenue(self):
        """Виручка: вага × ціна за кг, округлена до копійок."""
        return (Decimal(self.weight_kg) * Decimal(self.price_per_kg)).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
