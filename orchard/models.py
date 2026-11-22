from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

MIN_PLANTING_YEAR = 1950


def current_year():
    """Поточний рік (за часовим поясом проєкту). Використовується як верхня межа року садіння."""
    return timezone.localdate().year


class Culture(models.TextChoices):
    CHERRY = "cherry", "Черешня"
    APRICOT = "apricot", "Абрикос"
    PEACH = "peach", "Персик"
    APPLE = "apple", "Яблуня"
    PLUM = "plum", "Слива"
    PEAR = "pear", "Груша"
    OTHER = "other", "Інше"


class Variety(models.Model):
    name = models.CharField("назва", max_length=100, unique=True)
    culture = models.CharField("культура", max_length=20, choices=Culture.choices)
    ripening_period = models.CharField(
        "період дозрівання", max_length=100, help_text="Наприклад: «червень»."
    )
    notes = models.TextField("примітки", blank=True)

    class Meta:
        verbose_name = "сорт"
        verbose_name_plural = "сорти"
        ordering = ["culture", "name"]

    def __str__(self):
        return self.name


class Plot(models.Model):
    name = models.CharField("назва", max_length=100, unique=True)
    area_ha = models.DecimalField(
        "площа, га",
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    description = models.TextField("опис", blank=True)

    class Meta:
        verbose_name = "ділянка"
        verbose_name_plural = "ділянки"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(area_ha__gt=0),
                name="plot_area_positive",
                violation_error_message="Площа має бути більшою за нуль.",
            ),
        ]

    def __str__(self):
        return self.name


class Planting(models.Model):
    plot = models.ForeignKey(
        Plot, on_delete=models.PROTECT, related_name="plantings", verbose_name="ділянка"
    )
    variety = models.ForeignKey(
        Variety, on_delete=models.PROTECT, related_name="plantings", verbose_name="сорт"
    )
    rootstock = models.CharField("підщепа", max_length=100, blank=True)
    planting_year = models.PositiveSmallIntegerField(
        "рік садіння",
        validators=[MinValueValidator(MIN_PLANTING_YEAR), MaxValueValidator(current_year)],
    )
    tree_count = models.PositiveIntegerField(
        "кількість дерев", validators=[MinValueValidator(1)]
    )
    notes = models.TextField("примітки", blank=True)

    class Meta:
        verbose_name = "насадження"
        verbose_name_plural = "насадження"
        ordering = ["plot__name", "variety__name", "planting_year"]
        constraints = [
            models.UniqueConstraint(
                fields=["plot", "variety", "planting_year"],
                name="planting_unique_plot_variety_year",
                violation_error_message=(
                    "На цій ділянці вже є насадження цього сорту з таким роком садіння."
                ),
            ),
            models.CheckConstraint(
                condition=models.Q(tree_count__gte=1),
                name="planting_tree_count_min_1",
                violation_error_message="Кількість дерев має бути не меншою за 1.",
            ),
            models.CheckConstraint(
                condition=models.Q(planting_year__gte=MIN_PLANTING_YEAR),
                name="planting_year_min_1950",
                violation_error_message=f"Рік садіння не може бути раніше {MIN_PLANTING_YEAR}.",
            ),
        ]

    def __str__(self):
        return f"{self.variety} ({self.plot}, {self.planting_year})"

    @property
    def age(self):
        """Вік насадження в повних роках від поточної дати (за роком садіння)."""
        return current_year() - self.planting_year
