"""Бізнес-логіка застосунку finance: фільтри, підсумки, демо-дані.

Підсумки рахуються в Python з Decimal (як у harvest.services): SQLite виконує
арифметику над десятковими числами як над float.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from orchard.models import Variety

from .models import Expense, ExpenseCategory, Sale


def filter_expenses(category=None, date_from=None, date_to=None):
    """Витрати з необов'язковими фільтрами за категорією і датою (межі дат включно)."""
    qs = Expense.objects.select_related("created_by")
    if category:
        qs = qs.filter(category=category)
    if date_from:
        qs = qs.filter(date__gte=date_from)
    if date_to:
        qs = qs.filter(date__lte=date_to)
    return qs


def expense_total(expenses):
    """Сума витрат у наборі (Decimal, 0 для порожнього)."""
    return sum((expense.amount for expense in expenses), Decimal("0"))


def filter_sales(date_from=None, date_to=None):
    """Реалізація з необов'язковим фільтром за датою (межі включно)."""
    qs = Sale.objects.select_related("variety", "created_by")
    if date_from:
        qs = qs.filter(date__gte=date_from)
    if date_to:
        qs = qs.filter(date__lte=date_to)
    return qs


def sales_totals(sales):
    """Підсумки реалізації: {"weight_kg": усього кг, "revenue": усього виручки}.

    Виручка — сума округлених виручок окремих продажів (як у таблиці).
    """
    weight = Decimal("0")
    revenue = Decimal("0")
    for sale in sales:
        weight += sale.weight_kg
        revenue += sale.revenue
    return {"weight_kg": weight, "revenue": revenue}


# --- Демо-дані ------------------------------------------------------------

# (категорія, опис, днів тому, сума). Опис однозначно визначає демо-витрату.
DEMO_EXPENSES = [
    (ExpenseCategory.LABOR, "Обрізка дерев (підрядник)", 240, "15000.00"),
    (ExpenseCategory.FUEL, "Дизельне паливо, весна", 210, "7800.00"),
    (ExpenseCategory.FERTILIZERS, "Карбамід, 500 кг", 200, "9000.00"),
    (ExpenseCategory.FERTILIZERS, "Комплексне добриво NPK", 180, "12500.00"),
    (ExpenseCategory.EQUIPMENT, "Ремонт обприскувача", 160, "6200.00"),
    (ExpenseCategory.CHEMICALS, "Фунгіциди (Хорус 75 WG, Скор 250 EC)", 150, "18400.00"),
    (ExpenseCategory.FUEL, "Дизельне паливо, літо", 130, "8350.00"),
    (ExpenseCategory.CHEMICALS, "Інсектициди (Децис Профі, Актара 25 WG)", 120, "9600.00"),
    (ExpenseCategory.EQUIPMENT, "Ящики для врожаю, 200 шт.", 30, "5000.00"),
    (ExpenseCategory.OTHER, "Оренда холодильної камери", 10, "4500.00"),
]

# (сорт, днів тому, кг, ціна за кг, покупець). Лише сорти, для яких є демо-збори.
DEMO_SALES = [
    ("Мелітопольська чорна", 14, "200.00", "55.00", "ТОВ «Фрешмаркет»"),
    ("Мелітопольська чорна", 10, "150.00", "52.00", ""),
    ("Валерій Чкалов", 2, "250.00", "60.00", "ФОП Ткаченко"),
    ("Редхейвен", 3, "300.00", "38.00", "ТОВ «Фрешмаркет»"),
    ("Редхейвен", 1, "250.00", "36.50", ""),
    ("Золотий ювілей", 8, "300.00", "40.00", "Оптовий ринок"),
    ("Ананасний", 9, "180.00", "32.00", "ФОП Ткаченко"),
    ("Ананасний", 5, "140.00", "30.00", ""),
]


def _demo_date(today, days_ago):
    """«Сьогодні мінус N днів», але не раніше 1 січня поточного року."""
    return max(today - timedelta(days=days_ago), date(today.year, 1, 1))


@transaction.atomic
def create_demo_finance(author, today=None):
    """Створює демо-витрати й продажі за поточний рік. Потребує демо-сортів.

    Дати рахуються від today (за замовчуванням сьогодні) і не виходять за межі
    поточного року. Демо-витрата шукається за (категорія, опис), демо-продаж —
    за (сорт, вага, ціна): повторний запуск не дублює записи, а перераховує дати.
    Повертає словник із кількістю новостворених записів.
    """
    today = today or timezone.localdate()
    created = {"expenses": 0, "sales": 0}
    for category, description, days_ago, amount in DEMO_EXPENSES:
        _, is_new = Expense.objects.update_or_create(
            category=category,
            description=description,
            defaults={"date": _demo_date(today, days_ago), "amount": Decimal(amount)},
            create_defaults={
                "date": _demo_date(today, days_ago),
                "amount": Decimal(amount),
                "created_by": author,
            },
        )
        created["expenses"] += is_new
    for variety_name, days_ago, kg, price, buyer in DEMO_SALES:
        _, is_new = Sale.objects.update_or_create(
            variety=Variety.objects.get(name=variety_name),
            weight_kg=Decimal(kg),
            price_per_kg=Decimal(price),
            defaults={"date": _demo_date(today, days_ago), "buyer": buyer},
            create_defaults={
                "date": _demo_date(today, days_ago),
                "buyer": buyer,
                "created_by": author,
            },
        )
        created["sales"] += is_new
    return created
