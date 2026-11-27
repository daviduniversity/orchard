"""Бізнес-логіка застосунку harvest: реєстрація збору, журнал, виплати, демо-дані.

Реєстрація збору (створення і редагування) йде лише через register_harvest:
вона перевіряє обмеження моделі та правило періоду очікування
(treatments.services.check_harvest_allowed) і не зберігає збір, якщо правило
порушено. Винятків для ролей немає.
"""

from dataclasses import dataclass
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from orchard.models import Culture
from orchard.services import demo_date, demo_planting
from treatments.services import check_harvest_allowed

from .models import Harvest, Worker


def harvest_block_message(planting, harvest_date, check):
    """Текст повідомлення, чому збір у harvest_date заборонений."""
    treatment = check.blocking_treatment
    return (
        f"Збір із насадження «{planting}» {harvest_date:%d.%m.%Y} заборонено: "
        f"{treatment.date:%d.%m.%Y} проведено обробку препаратом «{treatment.product}» "
        f"(період очікування {treatment.product.waiting_period_days} дн.). "
        f"Збір дозволений з {check.safe_date:%d.%m.%Y}."
    )


@transaction.atomic
def register_harvest(
    *, planting, worker, date, weight_kg, rate_per_kg, created_by, notes="", harvest=None
):
    """Створює новий збір або (якщо передано harvest) оновлює наявний.

    Спочатку перевіряє обмеження моделі (full_clean), потім правило періоду
    очікування на дату збору. Якщо збір заборонений, кидає ValidationError
    з назвою препарату, датою обробки і датою, з якої збір дозволений,
    і нічого не зберігає. При редагуванні автор запису (created_by) не змінюється.
    Повертає збережений Harvest.
    """
    if harvest is None:
        harvest = Harvest(created_by=created_by)
    harvest.planting = planting
    harvest.worker = worker
    harvest.date = date
    harvest.weight_kg = weight_kg
    harvest.rate_per_kg = rate_per_kg
    harvest.notes = notes
    harvest.full_clean()

    check = check_harvest_allowed(planting, date)
    if not check.allowed:
        raise ValidationError(harvest_block_message(planting, date, check), code="waiting_period")

    harvest.save()
    return harvest


def filter_harvests(planting=None, worker=None, date_from=None, date_to=None):
    """Журнал збору з необов'язковими фільтрами (межі дат включно)."""
    qs = Harvest.objects.select_related("planting__plot", "planting__variety", "worker")
    if planting:
        qs = qs.filter(planting=planting)
    if worker:
        qs = qs.filter(worker=worker)
    if date_from:
        qs = qs.filter(date__gte=date_from)
    if date_to:
        qs = qs.filter(date__lte=date_to)
    return qs


def totals(harvests):
    """Підсумки за переліком зборів: {"weight_kg": усього кг, "amount": усього суми}.

    Сума рахується як сума округлених сум окремих зборів (так, як їх показано в журналі).
    """
    weight = Decimal("0")
    amount = Decimal("0")
    for harvest in harvests:
        weight += harvest.weight_kg
        amount += harvest.amount
    return {"weight_kg": weight, "amount": amount}


@dataclass
class PayoutRow:
    worker: Worker
    harvest_count: int
    weight_kg: Decimal
    amount: Decimal


def payouts_for_period(date_from, date_to):
    """Виплати працівникам за збори з датою від date_from до date_to (обидві межі включно).

    Повертає (rows, total): rows — список PayoutRow, лише працівники, що мають
    збори в періоді, упорядковані за ПІБ; total — словник
    {"harvest_count", "weight_kg", "amount"} по всіх рядках.
    """
    rows = {}
    for harvest in filter_harvests(date_from=date_from, date_to=date_to):
        row = rows.get(harvest.worker_id)
        if row is None:
            row = rows[harvest.worker_id] = PayoutRow(
                worker=harvest.worker,
                harvest_count=0,
                weight_kg=Decimal("0"),
                amount=Decimal("0"),
            )
        row.harvest_count += 1
        row.weight_kg += harvest.weight_kg
        row.amount += harvest.amount
    result = sorted(rows.values(), key=lambda r: (r.worker.full_name, r.worker.pk))
    total = {
        "harvest_count": sum(r.harvest_count for r in result),
        "weight_kg": sum((r.weight_kg for r in result), Decimal("0")),
        "amount": sum((r.amount for r in result), Decimal("0")),
    }
    return result, total


# --- Демо-дані ------------------------------------------------------------

DEMO_WORKERS = [
    {"full_name": "Бондар Марія Василівна", "phone": "+380937654321"},
    {"full_name": "Іваненко Петро Миколайович", "phone": "+380671234567"},
    {"full_name": "Коваль Оксана Іванівна", "phone": "+380501112233"},
    {"full_name": "Мельник Олег Степанович", "phone": ""},
    {"full_name": "Шевчук Андрій Петрович", "phone": ""},
]

# Ставка за кг однакова в межах культури: черешня найвища, яблуня найнижча.
DEMO_RATES = {
    Culture.CHERRY: Decimal("9.00"),
    Culture.APRICOT: Decimal("6.00"),
    Culture.PEACH: Decimal("5.50"),
    Culture.APPLE: Decimal("3.50"),
}

# (сорт, років тому, місяць, день, працівник, кг). Один запис — одна людина за
# один день: черешня 55–80 кг, абрикос 105–130, персик 135–160, яблуня 190–250.
# Дати в межах періоду дозрівання сорту (Variety.ripening_period) і після
# закінчення періоду очікування сезонних обробок (treatments.services).
# Збори є для 6 із 10 демо-сортів, щоб усього їх було 15–20 за поточний рік.
DEMO_HARVESTS = [
    # Поточний рік.
    ("Валерій Чкалов", 0, 6, 4, "Іваненко Петро Миколайович", "62.50"),
    ("Валерій Чкалов", 0, 6, 6, "Коваль Оксана Іванівна", "58.00"),
    ("Валерій Чкалов", 0, 6, 9, "Бондар Марія Василівна", "71.20"),
    ("Мелітопольська чорна", 0, 6, 16, "Шевчук Андрій Петрович", "66.00"),
    ("Мелітопольська чорна", 0, 6, 18, "Мельник Олег Степанович", "74.50"),
    ("Мелітопольська чорна", 0, 6, 21, "Іваненко Петро Миколайович", "69.30"),
    ("Краснощокий", 0, 7, 8, "Коваль Оксана Іванівна", "118.00"),
    ("Краснощокий", 0, 7, 10, "Бондар Марія Василівна", "126.40"),
    ("Краснощокий", 0, 7, 13, "Шевчук Андрій Петрович", "109.60"),
    ("Редхейвен", 0, 7, 24, "Мельник Олег Степанович", "142.00"),
    ("Редхейвен", 0, 7, 27, "Іваненко Петро Миколайович", "155.50"),
    ("Редхейвен", 0, 7, 30, "Коваль Оксана Іванівна", "138.50"),
    ("Голден Делішес", 0, 9, 10, "Бондар Марія Василівна", "205.00"),
    ("Голден Делішес", 0, 9, 14, "Шевчук Андрій Петрович", "228.50"),
    ("Голден Делішес", 0, 9, 17, "Мельник Олег Степанович", "196.50"),
    ("Ренет Симиренка", 0, 10, 6, "Іваненко Петро Миколайович", "214.00"),
    ("Ренет Симиренка", 0, 10, 8, "Коваль Оксана Іванівна", "236.50"),
    ("Ренет Симиренка", 0, 10, 13, "Бондар Марія Василівна", "192.50"),
    ("Ренет Симиренка", 0, 10, 16, "Шевчук Андрій Петрович", "247.00"),
    # Минулий рік.
    ("Мелітопольська чорна", 1, 6, 17, "Іваненко Петро Миколайович", "64.00"),
    ("Мелітопольська чорна", 1, 6, 20, "Коваль Оксана Іванівна", "70.50"),
    ("Краснощокий", 1, 7, 9, "Бондар Марія Василівна", "112.00"),
    ("Краснощокий", 1, 7, 12, "Мельник Олег Степанович", "121.50"),
    ("Редхейвен", 1, 7, 25, "Шевчук Андрій Петрович", "148.00"),
    ("Ренет Симиренка", 1, 10, 7, "Іваненко Петро Миколайович", "220.00"),
    ("Ренет Симиренка", 1, 10, 14, "Бондар Марія Василівна", "205.50"),
]

DEMO_NOTE = "Демо-запис"


@transaction.atomic
def create_demo_harvests(author, today=None):
    """Створює демо-працівників і збори. Потребує демо-насаджень і демо-обробок.

    Збори мають фіксовані дати поточного й минулого календарного року (рік
    береться з today, за замовчуванням сьогодні); збір з датою, що ще не настала,
    пропускається. Запис іде лише через register_harvest, тому правило періоду
    очікування не обходиться: якщо збір на свою дату заборонений (наприклад, після
    ручних змін обробок), він пропускається. Демо-збір шукається за (насадження,
    працівник, дата, примітка «Демо-запис»): наявний не змінюється, тож повторний
    запуск нічого не дублює.
    Повертає словник із кількістю новостворених і пропущених через період очікування записів.
    """
    today = today or timezone.localdate()
    created = {"workers": 0, "harvests": 0, "skipped": 0}
    workers = {}
    for data in DEMO_WORKERS:
        worker, is_new = Worker.objects.get_or_create(
            full_name=data["full_name"], defaults={"phone": data["phone"]}
        )
        workers[worker.full_name] = worker
        created["workers"] += is_new
    for variety_name, years_ago, month, day, worker_name, kg in DEMO_HARVESTS:
        harvest_date = demo_date(today, years_ago, month, day)
        if harvest_date is None:
            continue
        planting = demo_planting(variety_name)
        worker = workers[worker_name]
        if Harvest.objects.filter(
            planting=planting, worker=worker, date=harvest_date, notes=DEMO_NOTE
        ).exists():
            continue
        try:
            register_harvest(
                planting=planting,
                worker=worker,
                date=harvest_date,
                weight_kg=Decimal(kg),
                rate_per_kg=DEMO_RATES[planting.variety.culture],
                created_by=author,
                notes=DEMO_NOTE,
            )
        except ValidationError:
            created["skipped"] += 1
            continue
        created["harvests"] += 1
    return created
