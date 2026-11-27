"""Бізнес-логіка застосунку harvest: реєстрація збору, журнал, виплати, демо-дані.

Реєстрація збору (створення і редагування) йде лише через register_harvest:
вона перевіряє обмеження моделі та правило періоду очікування
(treatments.services.check_harvest_allowed) і не зберігає збір, якщо правило
порушено. Винятків для ролей немає.
"""

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from orchard.models import Planting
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

# (ділянка, сорт, рік садіння, працівник, днів тому, кг, ставка за кг).
# Лише насадження, збір яких дозволений за демо-обробками з treatments.services,
# і дати всередині дозволених вікон. Пара (насадження, працівник) не повторюється.
DEMO_HARVESTS = [
    ("Ділянка 1 (північна)", "Мелітопольська чорна", 2015, "Іваненко Петро Миколайович", 18, "142.50", "8.00"),
    ("Ділянка 1 (північна)", "Мелітопольська чорна", 2015, "Коваль Оксана Іванівна", 15, "128.00", "8.00"),
    ("Ділянка 1 (північна)", "Мелітопольська чорна", 2015, "Шевчук Андрій Петрович", 12, "97.30", "8.00"),
    ("Ділянка 2 (центральна)", "Валерій Чкалов", 2012, "Бондар Марія Василівна", 5, "118.40", "8.50"),
    ("Ділянка 2 (центральна)", "Валерій Чкалов", 2012, "Іваненко Петро Миколайович", 3, "135.00", "8.50"),
    ("Ділянка 2 (центральна)", "Валерій Чкалов", 2012, "Мельник Олег Степанович", 1, "86.20", "8.50"),
    ("Ділянка 3 (південна)", "Редхейвен", 2017, "Коваль Оксана Іванівна", 7, "210.00", "7.00"),
    ("Ділянка 3 (південна)", "Редхейвен", 2017, "Шевчук Андрій Петрович", 4, "185.60", "7.00"),
    ("Ділянка 3 (південна)", "Редхейвен", 2017, "Бондар Марія Василівна", 2, "198.00", "7.00"),
    ("Ділянка 3 (південна)", "Золотий ювілей", 2020, "Мельник Олег Степанович", 14, "164.00", "7.00"),
    ("Ділянка 3 (південна)", "Золотий ювілей", 2020, "Іваненко Петро Миколайович", 9, "171.80", "7.00"),
    ("Ділянка 3 (південна)", "Золотий ювілей", 2020, "Коваль Оксана Іванівна", 0, "95.00", "7.00"),
    ("Ділянка 3 (південна)", "Ананасний", 2021, "Шевчук Андрій Петрович", 20, "112.00", "6.50"),
    ("Ділянка 3 (південна)", "Ананасний", 2021, "Бондар Марія Василівна", 10, "124.70", "6.50"),
    ("Ділянка 3 (південна)", "Ананасний", 2021, "Мельник Олег Степанович", 6, "103.50", "6.50"),
]

DEMO_NOTE = "Демо-запис"


@transaction.atomic
def create_demo_harvests(author, today=None):
    """Створює демо-працівників і збори. Потребує демо-насаджень і демо-обробок.

    Дати зборів рахуються від today (за замовчуванням сьогодні). Збір додається
    лише для насадження, збір якого дозволений на today, і лише через
    register_harvest, тому правило періоду очікування не обходиться. Якщо
    перевірка не проходить (наприклад, після ручних змін обробок), запис
    пропускається. Демо-збори шукаються за (насадження, працівник, примітка
    «Демо-запис»): повторний запуск не дублює їх, а перераховує дати.
    Повертає словник із кількістю новостворених і пропущених записів.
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
    for plot_name, variety_name, year, worker_name, days_ago, kg, rate in DEMO_HARVESTS:
        planting = Planting.objects.get(
            plot__name=plot_name, variety__name=variety_name, planting_year=year
        )
        if not check_harvest_allowed(planting, today).allowed:
            created["skipped"] += 1
            continue
        worker = workers[worker_name]
        existing = Harvest.objects.filter(planting=planting, worker=worker, notes=DEMO_NOTE).first()
        try:
            register_harvest(
                planting=planting,
                worker=worker,
                date=today - timedelta(days=days_ago),
                weight_kg=Decimal(kg),
                rate_per_kg=Decimal(rate),
                created_by=author,
                notes=DEMO_NOTE,
                harvest=existing,
            )
        except ValidationError:
            created["skipped"] += 1
            continue
        created["harvests"] += existing is None
    return created
