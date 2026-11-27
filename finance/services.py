"""Бізнес-логіка застосунку finance: фільтри, підсумки, демо-дані.

Підсумки рахуються в Python з Decimal (як у harvest.services): SQLite виконує
арифметику над десятковими числами як над float.
"""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from orchard.models import Variety
from orchard.services import demo_date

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

# Суми умовні, підібрані вручну (без випадкових чисел): за повний поточний рік звіт
# «Прибутковість» дає помірно додатний прибуток (близько 16 % від виручки).
# Витрати рознесено за сезоном: техніка раз на рік, добрива навесні, засоби
# захисту травень–серпень, пальне й оплата праці (сортування, пакування) у сезон збору.
# (років тому, місяць, день, категорія, опис, сума).
DEMO_EXPENSES = [
    (0, 3, 4, ExpenseCategory.EQUIPMENT, "Ремонт і техогляд обприскувача", "5800.00"),
    (0, 3, 18, ExpenseCategory.FERTILIZERS, "Карбамід, 400 кг", "7200.00"),
    (0, 4, 14, ExpenseCategory.FERTILIZERS, "Комплексне добриво NPK", "6500.00"),
    (0, 5, 8, ExpenseCategory.CHEMICALS, "Фунгіциди (Хорус 75 WG, Скор 250 EC)", "7400.00"),
    (0, 6, 2, ExpenseCategory.CHEMICALS, "Інсектициди (Децис Профі, Актара 25 WG)", "4200.00"),
    (0, 6, 8, ExpenseCategory.FUEL, "Дизельне паливо, збір черешні", "2400.00"),
    (0, 7, 9, ExpenseCategory.FUEL, "Дизельне паливо, збір абрикоса й персика", "2800.00"),
    (0, 7, 20, ExpenseCategory.LABOR, "Сортування й пакування, липень", "2600.00"),
    (0, 8, 4, ExpenseCategory.CHEMICALS, "Засоби захисту перед збором яблук", "3100.00"),
    (0, 9, 12, ExpenseCategory.FUEL, "Дизельне паливо, збір яблук", "3000.00"),
    (0, 10, 10, ExpenseCategory.LABOR, "Сортування й пакування, жовтень", "3000.00"),
]

# (сорт, років тому, місяць, день, кг, ціна за кг, покупець). Для кожного сорту
# продано 70–90 % зібраних за рік кг (harvest.services.DEMO_HARVESTS), перший
# продаж не раніше першого збору сорту, ціна за кг вища за ставку збору.
DEMO_SALES = [
    # Поточний рік.
    ("Валерій Чкалов", 0, 6, 6, "90.00", "80.00", "ФОП Ткаченко"),
    ("Валерій Чкалов", 0, 6, 10, "72.00", "76.00", ""),
    ("Мелітопольська чорна", 0, 6, 19, "100.00", "78.00", "ТОВ «Фрешмаркет»"),
    ("Мелітопольська чорна", 0, 6, 23, "75.00", "74.00", ""),
    ("Краснощокий", 0, 7, 11, "150.00", "42.00", "Оптовий ринок"),
    ("Краснощокий", 0, 7, 15, "140.00", "38.00", "ФОП Ткаченко"),
    ("Редхейвен", 0, 7, 28, "180.00", "45.00", "ТОВ «Фрешмаркет»"),
    ("Редхейвен", 0, 8, 1, "175.00", "42.00", "Оптовий ринок"),
    ("Голден Делішес", 0, 9, 16, "300.00", "16.00", "ТОВ «Фрешмаркет»"),
    ("Голден Делішес", 0, 9, 25, "220.00", "15.00", ""),
    ("Ренет Симиренка", 0, 10, 12, "350.00", "17.00", "ТОВ «Фрешмаркет»"),
    ("Ренет Симиренка", 0, 10, 28, "380.00", "15.50", "Оптовий ринок"),
    # Минулий рік.
    ("Мелітопольська чорна", 1, 6, 21, "110.00", "72.00", "ТОВ «Фрешмаркет»"),
    ("Краснощокий", 1, 7, 14, "190.00", "36.00", "Оптовий ринок"),
    ("Ренет Симиренка", 1, 10, 15, "330.00", "14.00", "ФОП Ткаченко"),
]


@transaction.atomic
def create_demo_finance(author, today=None):
    """Створює демо-витрати й продажі за поточний і минулий рік. Потребує демо-сортів.

    Дати фіксовані в календарному році (рік береться з today, за замовчуванням
    сьогодні); запис з датою, що ще не настала, пропускається. Демо-витрата
    шукається за (категорія, опис, дата), демо-продаж — за (сорт, дата, вага, ціна):
    повторний запуск не дублює записи.
    Повертає словник із кількістю новостворених записів.
    """
    today = today or timezone.localdate()
    created = {"expenses": 0, "sales": 0}
    for years_ago, month, day, category, description, amount in DEMO_EXPENSES:
        expense_date = demo_date(today, years_ago, month, day)
        if expense_date is None:
            continue
        _, is_new = Expense.objects.get_or_create(
            category=category,
            description=description,
            date=expense_date,
            defaults={"amount": Decimal(amount), "created_by": author},
        )
        created["expenses"] += is_new
    for variety_name, years_ago, month, day, kg, price, buyer in DEMO_SALES:
        sale_date = demo_date(today, years_ago, month, day)
        if sale_date is None:
            continue
        _, is_new = Sale.objects.get_or_create(
            variety=Variety.objects.get(name=variety_name),
            date=sale_date,
            weight_kg=Decimal(kg),
            price_per_kg=Decimal(price),
            defaults={"buyer": buyer, "created_by": author},
        )
        created["sales"] += is_new
    return created
