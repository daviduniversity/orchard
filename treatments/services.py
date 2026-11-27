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

from orchard.services import demo_date, demo_planting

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

# Сезонні обробки: (сорт, років тому, місяць, день, препарат, доза).
# Весною: Бордоська суміш до цвітіння (квітень), фунгіцид після цвітіння (кінець
# квітня — травень). Захисна обробка за 2–6 тижнів до початку збору сорту, так що
# період очікування препарату закінчується до першого збору (див. harvest.services).
DEMO_TREATMENTS = [
    # Поточний рік: до цвітіння.
    ("Валерій Чкалов", 0, 4, 2, "Бордоська суміш", "20"),
    ("Мелітопольська чорна", 0, 4, 2, "Бордоська суміш", "22"),
    ("Регіна", 0, 4, 3, "Бордоська суміш", "25"),
    ("Краснощокий", 0, 4, 1, "Бордоська суміш", "24"),
    ("Ананасний", 0, 4, 1, "Бордоська суміш", "15"),
    ("Редхейвен", 0, 4, 7, "Бордоська суміш", "21"),
    ("Золотий ювілей", 0, 4, 7, "Бордоська суміш", "16"),
    ("Голден Делішес", 0, 4, 15, "Бордоська суміш", "70"),
    ("Айдаред", 0, 4, 16, "Бордоська суміш", "36"),
    ("Ренет Симиренка", 0, 4, 16, "Бордоська суміш", "48"),
    # Поточний рік: після цвітіння.
    ("Валерій Чкалов", 0, 4, 25, "Хорус 75 WG", "500"),
    ("Мелітопольська чорна", 0, 4, 26, "Хорус 75 WG", "560"),
    ("Регіна", 0, 4, 28, "Хорус 75 WG", "640"),
    ("Краснощокий", 0, 4, 24, "Хорус 75 WG", "600"),
    ("Ананасний", 0, 4, 24, "Хорус 75 WG", "360"),
    ("Редхейвен", 0, 5, 6, "Скор 250 EC", "340"),
    ("Золотий ювілей", 0, 5, 6, "Скор 250 EC", "260"),
    ("Голден Делішес", 0, 5, 18, "Скор 250 EC", "1200"),
    ("Айдаред", 0, 5, 19, "Скор 250 EC", "600"),
    ("Ренет Симиренка", 0, 5, 20, "Скор 250 EC", "800"),
    # Поточний рік: захисні перед збором.
    ("Валерій Чкалов", 0, 5, 15, "Актара 25 WG", "75"),
    ("Мелітопольська чорна", 0, 5, 20, "Скор 250 EC", "360"),
    ("Регіна", 0, 6, 10, "Актара 25 WG", "96"),
    ("Краснощокий", 0, 6, 10, "Скор 250 EC", "390"),
    ("Ананасний", 0, 6, 25, "Актара 25 WG", "54"),
    ("Редхейвен", 0, 6, 18, "Децис Профі", "105"),
    ("Золотий ювілей", 0, 7, 10, "Скор 250 EC", "260"),
    ("Голден Делішес", 0, 8, 5, "Децис Профі", "360"),
    ("Айдаред", 0, 8, 25, "Скор 250 EC", "600"),
    ("Ренет Симиренка", 0, 8, 28, "Хорус 75 WG", "1200"),
    ("Ренет Симиренка", 0, 9, 10, "Актара 25 WG", "180"),
    # Минулий рік: для сортів, що мають збори минулого року.
    ("Мелітопольська чорна", 1, 4, 3, "Бордоська суміш", "22"),
    ("Мелітопольська чорна", 1, 5, 21, "Скор 250 EC", "360"),
    ("Краснощокий", 1, 4, 2, "Бордоська суміш", "24"),
    ("Краснощокий", 1, 6, 12, "Скор 250 EC", "390"),
    ("Редхейвен", 1, 4, 8, "Бордоська суміш", "21"),
    ("Редхейвен", 1, 6, 20, "Децис Профі", "105"),
    ("Ренет Симиренка", 1, 4, 17, "Бордоська суміш", "48"),
    ("Ренет Симиренка", 1, 8, 29, "Хорус 75 WG", "1200"),
]

# Осінні обробки: (сорт, днів тому, препарат, доза). Днів тому менше за період
# очікування препарату, тому на дату запуску ці насадження заблоковані, і в колонці
# «Статус збору» є і «Дозволено», і «Заборонено». На збори, зареєстровані раніше
# за дату обробки, вони не впливають (див. check_harvest_allowed).
DEMO_AUTUMN_TREATMENTS = [
    ("Регіна", 6, "Бордоська суміш", "25"),
    ("Краснощокий", 4, "Актара 25 WG", "90"),
    ("Голден Делішес", 12, "Децис Профі", "360"),
    ("Айдаред", 18, "Хорус 75 WG", "900"),
    ("Ренет Симиренка", 9, "Скор 250 EC", "800"),
]

DEMO_NOTE = "Демо-запис"
DEMO_AUTUMN_NOTE = "Демо-запис, осіння обробка"


@transaction.atomic
def create_demo_treatments(author, today=None):
    """Створює демо-препарати й обробки. Потребує демо-насаджень (create_demo_orchard).

    Сезонні обробки мають фіксовані дати поточного й минулого календарного року
    (рік береться з today, за замовчуванням сьогодні); обробка з датою, що ще не
    настала, пропускається. Сезонна обробка шукається за (насадження, препарат,
    дата, примітка «Демо-запис»). Осінні обробки мають дату «today мінус N днів»
    і шукаються за (насадження, препарат, примітка «Демо-запис, осіння обробка»),
    тож повторний запуск їх не дублює, а лише зсуває дату.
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
    for variety_name, years_ago, month, day, product_name, dose in DEMO_TREATMENTS:
        treatment_date = demo_date(today, years_ago, month, day)
        if treatment_date is None:
            continue
        _, is_new = Treatment.objects.update_or_create(
            planting=demo_planting(variety_name),
            product=products[product_name],
            date=treatment_date,
            notes=DEMO_NOTE,
            defaults={"dose": dose},
            create_defaults={"dose": dose, "created_by": author},
        )
        created["treatments"] += is_new
    for variety_name, days_ago, product_name, dose in DEMO_AUTUMN_TREATMENTS:
        treatment_date = today - timedelta(days=days_ago)
        _, is_new = Treatment.objects.update_or_create(
            planting=demo_planting(variety_name),
            product=products[product_name],
            notes=DEMO_AUTUMN_NOTE,
            defaults={"date": treatment_date, "dose": dose},
            create_defaults={"date": treatment_date, "dose": dose, "created_by": author},
        )
        created["treatments"] += is_new
    return created
