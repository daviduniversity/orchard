"""Бізнес-логіка застосунку reports: звіти, CSV-експорт, показники дашборду.

Усі суми рахуються в Python з Decimal (SQLite виконує арифметику над
десятковими числами як над float). Сума кожного збору (Harvest.amount) і
виручка кожного продажу (Sale.revenue) спочатку округлюються до копійок,
потім підсумовуються — так звіти збігаються з сумою рядків журналів.

Формула прибутковості за рік Y
------------------------------
Для кожного сорту:
    виручка сорту  = Σ (вага × ціна за кг) продажів сорту з датою в році Y;
    виплати сорту  = Σ (вага × ставка за кг) зборів з насаджень цього сорту
                     з датою в році Y;
    результат сорту = виручка сорту − виплати сорту.
Загальні витрати (Expense) не прив'язані до сорту, тому по сортах не
розподіляються і віднімаються лише від загального підсумку:
    прибуток за рік = Σ результатів сортів − Σ витрат з датою в році Y.
"""

import csv
import io
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.utils import timezone

from finance.models import Expense, Sale
from finance.services import expense_total, sales_totals
from harvest.models import Harvest
from harvest.services import payouts_for_period, totals
from orchard.models import Planting, Variety
from orchard.services import total_trees
from treatments.models import Treatment
from treatments.services import harvest_status_by_planting

ZERO = Decimal("0")


def available_years(today=None):
    """Роки, за які є збори, продажі чи витрати, плюс поточний; від новіших до старіших."""
    years = {(today or timezone.localdate()).year}
    for model in (Harvest, Sale, Expense):
        years.update(d.year for d in model.objects.dates("date", "year"))
    return sorted(years, reverse=True)


# --- Урожай за сортами і роками -------------------------------------------


@dataclass
class VarietyYearRow:
    variety: Variety
    by_year: list  # кг за кожен рік зі списку years звіту, у тому самому порядку
    total: Decimal


def harvest_by_variety_year():
    """Зібрано кг по кожному сорту за кожен рік (сезон = календарний рік дати збору).

    Повертає {"years": [роки за зростанням], "rows": [VarietyYearRow за назвою сорту],
    "year_totals": [кг за рік по всіх сортах], "total": усього кг}.
    У звіт потрапляють лише сорти й роки, для яких є збори.
    """
    kg = defaultdict(lambda: defaultdict(Decimal))
    varieties = {}
    years = set()
    for harvest in Harvest.objects.select_related("planting__variety"):
        variety = harvest.planting.variety
        varieties[variety.pk] = variety
        kg[variety.pk][harvest.date.year] += harvest.weight_kg
        years.add(harvest.date.year)
    years = sorted(years)
    rows = []
    for variety in sorted(varieties.values(), key=lambda v: (v.name, v.pk)):
        by_year = [kg[variety.pk].get(year, ZERO) for year in years]
        rows.append(VarietyYearRow(variety=variety, by_year=by_year, total=sum(by_year, ZERO)))
    year_totals = [sum((row.by_year[i] for row in rows), ZERO) for i in range(len(years))]
    return {
        "years": years,
        "rows": rows,
        "year_totals": year_totals,
        "total": sum(year_totals, ZERO),
    }


# --- Прибутковість за сортами ---------------------------------------------


@dataclass
class ProfitRow:
    variety: Variety
    revenue: Decimal
    harvest_cost: Decimal

    @property
    def profit(self):
        return self.revenue - self.harvest_cost


def profitability_by_variety(year):
    """Прибутковість сортів за рік year (формулу див. у docstring модуля).

    Повертає {"year", "rows": [ProfitRow за назвою сорту], "revenue_total",
    "harvest_cost_total", "gross_profit" (Σ результатів сортів), "expenses"
    (загальні витрати за рік), "net_profit" (gross_profit − expenses)}.
    У рядки потрапляють сорти, що мають продажі або збори в році.
    """
    revenue = defaultdict(Decimal)
    cost = defaultdict(Decimal)
    varieties = {}
    for sale in Sale.objects.filter(date__year=year).select_related("variety"):
        varieties[sale.variety_id] = sale.variety
        revenue[sale.variety_id] += sale.revenue
    for harvest in Harvest.objects.filter(date__year=year).select_related("planting__variety"):
        variety = harvest.planting.variety
        varieties[variety.pk] = variety
        cost[variety.pk] += harvest.amount
    rows = [
        ProfitRow(variety=v, revenue=revenue.get(v.pk, ZERO), harvest_cost=cost.get(v.pk, ZERO))
        for v in sorted(varieties.values(), key=lambda v: (v.name, v.pk))
    ]
    revenue_total = sum((row.revenue for row in rows), ZERO)
    harvest_cost_total = sum((row.harvest_cost for row in rows), ZERO)
    gross_profit = revenue_total - harvest_cost_total
    expenses = expense_total(Expense.objects.filter(date__year=year))
    return {
        "year": year,
        "rows": rows,
        "revenue_total": revenue_total,
        "harvest_cost_total": harvest_cost_total,
        "gross_profit": gross_profit,
        "expenses": expenses,
        "net_profit": gross_profit - expenses,
    }


# --- CSV ------------------------------------------------------------------

# Крапка з комою і десяткова кома: так Excel з українськими регіональними
# налаштуваннями розбиває рядок на колонки і розпізнає числа.
CSV_DELIMITER = ";"
CSV_BOM = "﻿"


def format_number(value):
    """Decimal → рядок з 2 знаками після коми і десятковою комою: 1234,50."""
    return f"{value:.2f}".replace(".", ",")


def build_csv(header, rows):
    """CSV-текст (UTF-8 з BOM на початку, щоб Excel правильно показав кирилицю)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=CSV_DELIMITER)
    writer.writerow(header)
    writer.writerows(rows)
    return CSV_BOM + buffer.getvalue()


def harvest_by_variety_year_csv(report):
    header = ["Сорт", *(f"{year}, кг" for year in report["years"]), "Усього, кг"]
    rows = [
        [row.variety.name, *map(format_number, row.by_year), format_number(row.total)]
        for row in report["rows"]
    ]
    rows.append(["Усього", *map(format_number, report["year_totals"]), format_number(report["total"])])
    return build_csv(header, rows)


def payouts_csv(rows, total):
    header = ["Працівник", "Кількість зборів", "Усього кг", "Сума до виплати, грн"]
    lines = [
        [row.worker.full_name, row.harvest_count, format_number(row.weight_kg), format_number(row.amount)]
        for row in rows
    ]
    lines.append(
        ["Усього", total["harvest_count"], format_number(total["weight_kg"]), format_number(total["amount"])]
    )
    return build_csv(header, lines)


def profitability_csv(report):
    """Рядки сортів, потім підсумки. Загальні витрати — окремим рядком зі знаком мінус
    у колонці результату, тож колонка результату сходиться до прибутку за рік."""
    header = ["Сорт", "Виручка, грн", "Виплати за збір, грн", "Результат, грн"]
    rows = [
        [
            row.variety.name,
            format_number(row.revenue),
            format_number(row.harvest_cost),
            format_number(row.profit),
        ]
        for row in report["rows"]
    ]
    rows.append(
        [
            "Усього за сортами",
            format_number(report["revenue_total"]),
            format_number(report["harvest_cost_total"]),
            format_number(report["gross_profit"]),
        ]
    )
    rows.append(["Загальні витрати", "", "", format_number(-report["expenses"])])
    rows.append(["Прибуток за рік", "", "", format_number(report["net_profit"])])
    return build_csv(header, rows)


# --- Дашборд --------------------------------------------------------------


def dashboard_stats(today=None):
    """Показники для обох ролей на дату today (за замовчуванням сьогодні).

    total_trees — усього дерев у всіх насадженнях; harvest_kg — зібрано кг за
    поточний рік; blocked_plantings — кількість насаджень, збір з яких сьогодні
    заборонений періодом очікування; latest_treatments — останні 5 обробок.
    """
    today = today or timezone.localdate()
    plantings = Planting.objects.all()
    statuses = harvest_status_by_planting(list(plantings), today)
    return {
        "year": today.year,
        "total_trees": total_trees(plantings),
        "harvest_kg": totals(Harvest.objects.filter(date__year=today.year))["weight_kg"],
        "blocked_plantings": sum(1 for check in statuses.values() if not check.allowed),
        "latest_treatments": list(
            Treatment.objects.select_related(
                "planting__plot", "planting__variety", "product"
            ).order_by("-date", "-id")[:5]
        ),
    }


def finance_stats(year):
    """Фінансові показники за рік (лише для власника): виплати, витрати, виручка."""
    _, payouts = payouts_for_period(date(year, 1, 1), date(year, 12, 31))
    return {
        "payouts": payouts["amount"],
        "expenses": expense_total(Expense.objects.filter(date__year=year)),
        "revenue": sales_totals(Sale.objects.filter(date__year=year))["revenue"],
    }
