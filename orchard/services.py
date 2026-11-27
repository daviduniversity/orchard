"""Бізнес-логіка застосунку orchard: фільтрація, підсумки, видалення, демо-дані."""

from collections import Counter
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import ProtectedError, Sum

from .models import Culture, Planting, Plot, Variety


def filter_plantings(culture=None, plot=None):
    """Насадження з необов'язковим фільтром за культурою сорту і ділянкою.

    culture: код культури (Culture) або порожнє значення, plot: Plot, його id або None.
    """
    qs = Planting.objects.select_related("plot", "variety")
    if culture:
        qs = qs.filter(variety__culture=culture)
    if plot:
        qs = qs.filter(plot=plot)
    return qs


def plot_plantings(plot):
    """Насадження однієї ділянки."""
    return filter_plantings(plot=plot)


def total_trees(plantings):
    """Сумарна кількість дерев у наборі насаджень (0, якщо набір порожній)."""
    return plantings.aggregate(total=Sum("tree_count"))["total"] or 0


def delete_object(obj):
    """Видаляє запис. Повертає (True, None) або (False, повідомлення), якщо запис використовується."""
    try:
        obj.delete()
    except ProtectedError as exc:
        counts = Counter(o._meta.verbose_name_plural for o in exc.protected_objects)
        related = ", ".join(f"{name}: {count}" for name, count in sorted(counts.items()))
        return False, (
            f"Неможливо видалити «{obj}»: запис використовується "
            f"(пов'язані записи — {related}). Спочатку видаліть або змініть їх."
        )
    return True, None


# --- Демо-дані ------------------------------------------------------------

DEMO_PLOTS = [
    {"name": "Ділянка 1 (північна)", "area_ha": Decimal("2.50")},
    {"name": "Ділянка 2 (центральна)", "area_ha": Decimal("3.20")},
    {"name": "Ділянка 3 (південна)", "area_ha": Decimal("1.80")},
]

DEMO_VARIETIES = [
    {"name": "Валерій Чкалов", "culture": Culture.CHERRY, "ripening_period": "червень"},
    {"name": "Мелітопольська чорна", "culture": Culture.CHERRY, "ripening_period": "червень"},
    {"name": "Регіна", "culture": Culture.CHERRY, "ripening_period": "липень"},
    {"name": "Краснощокий", "culture": Culture.APRICOT, "ripening_period": "липень"},
    {"name": "Ананасний", "culture": Culture.APRICOT, "ripening_period": "липень"},
    {"name": "Редхейвен", "culture": Culture.PEACH, "ripening_period": "кінець липня"},
    {"name": "Золотий ювілей", "culture": Culture.PEACH, "ripening_period": "серпень"},
    {"name": "Голден Делішес", "culture": Culture.APPLE, "ripening_period": "вересень"},
    {"name": "Айдаред", "culture": Culture.APPLE, "ripening_period": "вересень–жовтень"},
    {"name": "Ренет Симиренка", "culture": Culture.APPLE, "ripening_period": "жовтень"},
]

# (ділянка, сорт, підщепа, рік садіння, кількість дерев)
DEMO_PLANTINGS = [
    ("Ділянка 1 (північна)", "Регіна", "Магалебська вишня", 2015, 320),
    ("Ділянка 1 (північна)", "Мелітопольська чорна", "Магалебська вишня", 2015, 280),
    ("Ділянка 1 (північна)", "Голден Делішес", "М9", 2018, 900),
    ("Ділянка 2 (центральна)", "Валерій Чкалов", "Магалебська вишня", 2012, 250),
    ("Ділянка 2 (центральна)", "Краснощокий", "Алича", 2016, 300),
    ("Ділянка 2 (центральна)", "Ренет Симиренка", "ММ106", 2010, 600),
    ("Ділянка 2 (центральна)", "Айдаред", "ММ106", 2019, 450),
    ("Ділянка 3 (південна)", "Редхейвен", "Сіянець персика", 2017, 260),
    ("Ділянка 3 (південна)", "Золотий ювілей", "Сіянець персика", 2020, 200),
    ("Ділянка 3 (південна)", "Ананасний", "Алича", 2021, 180),
]


def demo_date(today, years_ago, month, day):
    """Дата демо-запису: день month/day року (today.year − years_ago).

    Демо-записи прив'язані до календаря садівництва, а не до «сьогодні мінус N днів».
    Повертає None, якщо дата ще не настала відносно today: такий запис пропускається.
    """
    value = date(today.year - years_ago, month, day)
    return value if value <= today else None


def demo_planting(variety_name):
    """Демо-насадження сорту (у демо-даних кожен сорт має одне насадження)."""
    plot_name, _, _, year, _ = next(p for p in DEMO_PLANTINGS if p[1] == variety_name)
    return Planting.objects.get(
        plot__name=plot_name, variety__name=variety_name, planting_year=year
    )


@transaction.atomic
def create_demo_orchard():
    """Створює демо-ділянки, сорти й насадження. Повторний запуск нічого не дублює.

    Повертає словник із кількістю новостворених записів кожного типу.
    """
    created = {"plots": 0, "varieties": 0, "plantings": 0}
    plots = {}
    for data in DEMO_PLOTS:
        plot, is_new = Plot.objects.get_or_create(
            name=data["name"], defaults={"area_ha": data["area_ha"]}
        )
        plots[plot.name] = plot
        created["plots"] += is_new
    varieties = {}
    for data in DEMO_VARIETIES:
        variety, is_new = Variety.objects.get_or_create(
            name=data["name"],
            defaults={"culture": data["culture"], "ripening_period": data["ripening_period"]},
        )
        varieties[variety.name] = variety
        created["varieties"] += is_new
    for plot_name, variety_name, rootstock, year, trees in DEMO_PLANTINGS:
        _, is_new = Planting.objects.get_or_create(
            plot=plots[plot_name],
            variety=varieties[variety_name],
            planting_year=year,
            defaults={"rootstock": rootstock, "tree_count": trees},
        )
        created["plantings"] += is_new
    return created
