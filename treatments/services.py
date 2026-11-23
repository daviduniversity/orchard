"""Бізнес-логіка застосунку treatments: фільтр журналу, період очікування, демо-дані.

Правило періоду очікування
--------------------------
Після обробки препаратом із періодом очікування N днів збір урожаю з цього
насадження дозволений, починаючи з дати «дата обробки + N днів» включно.
Приклад: обробка 10.06, N = 14 → збір заборонений 10.06–23.06, дозволений з 24.06.
Для N = 0 збір дозволений уже в день обробки.

Якщо обробок кілька (зокрема різними препаратами), діє найпізніша з таких дат.
Обробку, що блокує збір, називаємо «блокуючою»: це обробка з найпізнішою датою
дозволу (за однакової дати дозволу вибирається пізніша обробка).
"""

from dataclasses import dataclass
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from orchard.models import Planting

from .models import Product, ProductKind, Treatment, Unit


@dataclass(frozen=True)
class HarvestCheck:
    """Результат перевірки, чи можна збирати врожай у певну дату.

    allowed: чи дозволений збір;
    safe_date: дата, з якої збір дозволений з урахуванням обробок до дати збору
        (None, якщо таких обробок немає);
    blocking_treatment: обробка, через яку збір заборонений (None, якщо дозволений).
    """

    allowed: bool
    safe_date: date | None
    blocking_treatment: Treatment | None


def treatment_safe_date(treatment):
    """Дата, з якої (включно) дозволений збір після однієї обробки."""
    return treatment.date + timedelta(days=treatment.product.waiting_period_days)


def _latest_restriction(treatments):
    """Повертає (safe_date, treatment) з найпізнішою датою дозволу або (None, None)."""
    best = None
    for treatment in treatments:
        key = (treatment_safe_date(treatment), treatment.date, treatment.pk or 0)
        if best is None or key > best[0]:
            best = (key, treatment)
    if best is None:
        return None, None
    return best[0][0], best[1]


def _evaluate(treatments, harvest_date):
    """Застосовує правило до обробок із датою <= harvest_date."""
    relevant = [t for t in treatments if t.date <= harvest_date]
    safe_date, treatment = _latest_restriction(relevant)
    allowed = safe_date is None or harvest_date >= safe_date
    return HarvestCheck(
        allowed=allowed, safe_date=safe_date, blocking_treatment=None if allowed else treatment
    )


def _planting_treatments(planting):
    return planting.treatments.select_related("product")


def safe_harvest_date(planting):
    """Дата, з якої дозволений збір з насадження з урахуванням усіх його обробок.

    Дорівнює максимуму (дата обробки + період очікування препарату) по всіх
    обробках насадження. Повертає None, якщо обробок немає.
    """
    safe_date, _ = _latest_restriction(_planting_treatments(planting))
    return safe_date


def check_harvest_allowed(planting, harvest_date):
    """Чи можна зареєструвати збір із насадження в дату harvest_date.

    Враховуються лише обробки з датою <= harvest_date (обробки, зроблені після
    збору, на нього не впливають). Для кожної з них дата дозволу = дата обробки +
    період очікування препарату; safe_date — найпізніша з цих дат.
    Збір дозволений, якщо обробок немає або harvest_date >= safe_date
    (тобто в сам день safe_date збирати вже можна, а за день до нього — ні).

    Повертає HarvestCheck(allowed, safe_date, blocking_treatment);
    blocking_treatment заповнений лише тоді, коли збір заборонений.
    """
    return _evaluate(_planting_treatments(planting), harvest_date)


def harvest_status_by_planting(plantings, on_date=None):
    """Статус збору для кількох насаджень одним запитом до обробок.

    Повертає словник {planting.pk: HarvestCheck} на дату on_date (за замовчуванням сьогодні).
    """
    on_date = on_date or timezone.localdate()
    ids = [p.pk for p in plantings]
    by_planting = {pk: [] for pk in ids}
    for treatment in Treatment.objects.filter(
        planting_id__in=ids, date__lte=on_date
    ).select_related("product"):
        by_planting[treatment.planting_id].append(treatment)
    return {pk: _evaluate(items, on_date) for pk, items in by_planting.items()}


def attach_harvest_status(plantings, on_date=None):
    """Повертає список насаджень, у кожного атрибут harvest_check (HarvestCheck)."""
    plantings = list(plantings)
    statuses = harvest_status_by_planting(plantings, on_date)
    for planting in plantings:
        planting.harvest_check = statuses[planting.pk]
    return plantings


def filter_treatments(plot=None, product=None, date_from=None, date_to=None):
    """Журнал обробок з необов'язковими фільтрами (межі дат включно)."""
    qs = Treatment.objects.select_related(
        "planting__plot", "planting__variety", "product", "created_by"
    )
    if plot:
        qs = qs.filter(planting__plot=plot)
    if product:
        qs = qs.filter(product=product)
    if date_from:
        qs = qs.filter(date__gte=date_from)
    if date_to:
        qs = qs.filter(date__lte=date_to)
    return qs


# --- Демо-дані ------------------------------------------------------------

# Періоди очікування в демо-даних умовні, для демонстрації правила.
DEMO_PRODUCTS = [
    {"name": "Хорус 75 WG", "kind": ProductKind.FUNGICIDE, "unit": Unit.GRAM, "waiting_period_days": 28},
    {"name": "Скор 250 EC", "kind": ProductKind.FUNGICIDE, "unit": Unit.MILLILITER, "waiting_period_days": 21},
    {"name": "Бордоська суміш", "kind": ProductKind.FUNGICIDE, "unit": Unit.KILOGRAM, "waiting_period_days": 15},
    {"name": "Децис Профі", "kind": ProductKind.INSECTICIDE, "unit": Unit.GRAM, "waiting_period_days": 30},
    {"name": "Актара 25 WG", "kind": ProductKind.INSECTICIDE, "unit": Unit.GRAM, "waiting_period_days": 14},
    {"name": "Раундап", "kind": ProductKind.HERBICIDE, "unit": Unit.LITER, "waiting_period_days": 7},
    {"name": "Карбамід", "kind": ProductKind.FERTILIZER, "unit": Unit.KILOGRAM, "waiting_period_days": 0},
]

# (ділянка, сорт, рік садіння насадження, препарат, днів тому, доза)
DEMO_TREATMENTS = [
    ("Ділянка 1 (північна)", "Регіна", 2015, "Хорус 75 WG", 10, "640"),
    ("Ділянка 1 (північна)", "Регіна", 2015, "Карбамід", 3, "32"),
    ("Ділянка 1 (північна)", "Мелітопольська чорна", 2015, "Скор 250 EC", 40, "420"),
    ("Ділянка 1 (північна)", "Голден Делішес", 2018, "Децис Профі", 5, "125"),
    ("Ділянка 2 (центральна)", "Валерій Чкалов", 2012, "Бордоська суміш", 20, "25"),
    ("Ділянка 2 (центральна)", "Краснощокий", 2016, "Актара 25 WG", 7, "96"),
    ("Ділянка 2 (центральна)", "Ренет Симиренка", 2010, "Скор 250 EC", 60, "640"),
    ("Ділянка 2 (центральна)", "Ренет Симиренка", 2010, "Децис Профі", 12, "160"),
    ("Ділянка 2 (центральна)", "Айдаред", 2019, "Раундап", 2, "3.5"),
    ("Ділянка 3 (південна)", "Редхейвен", 2017, "Хорус 75 WG", 35, "520"),
]

DEMO_NOTE = "Демо-запис"


@transaction.atomic
def create_demo_treatments(author, today=None):
    """Створює демо-препарати й обробки. Потребує демо-насаджень (create_demo_orchard).

    Дати обробок рахуються від today (за замовчуванням сьогодні). Демо-обробки
    шукаються за (насадження, препарат, примітка «Демо-запис»), тому повторний
    запуск не дублює їх, а лише зсуває їхні дати відносно нової поточної дати.
    Повертає словник із кількістю новостворених записів.
    """
    today = today or timezone.localdate()
    created = {"products": 0, "treatments": 0}
    products = {}
    for data in DEMO_PRODUCTS:
        product, is_new = Product.objects.get_or_create(
            name=data["name"],
            defaults={k: v for k, v in data.items() if k != "name"},
        )
        products[product.name] = product
        created["products"] += is_new
    for plot_name, variety_name, year, product_name, days_ago, dose in DEMO_TREATMENTS:
        planting = Planting.objects.get(
            plot__name=plot_name, variety__name=variety_name, planting_year=year
        )
        _, is_new = Treatment.objects.update_or_create(
            planting=planting,
            product=products[product_name],
            notes=DEMO_NOTE,
            defaults={"date": today - timedelta(days=days_ago), "dose": dose},
            create_defaults={
                "date": today - timedelta(days=days_ago),
                "dose": dose,
                "created_by": author,
            },
        )
        created["treatments"] += is_new
    return created
