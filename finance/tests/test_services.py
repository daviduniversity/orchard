from datetime import date
from decimal import Decimal

import pytest

from finance import services
from finance.models import Expense, ExpenseCategory, Sale
from orchard.services import create_demo_orchard


def test_filter_expenses_without_filters_returns_all_newest_first(expenses):
    assert list(services.filter_expenses()) == list(reversed(expenses))


def test_filter_expenses_by_category(expenses):
    result = services.filter_expenses(category=ExpenseCategory.FUEL)
    assert {e.description for e in result} == {"Пальне, березень", "Пальне, квітень"}


def test_filter_expenses_by_dates_inclusive(expenses):
    result = services.filter_expenses(date_from=date(2026, 4, 15), date_to=date(2026, 4, 30))
    assert set(result) == {expenses[1], expenses[2]}


def test_filter_expenses_by_category_and_dates(expenses):
    result = services.filter_expenses(
        category=ExpenseCategory.FUEL, date_from=date(2026, 4, 1)
    )
    assert list(result) == [expenses[2]]


def test_expense_total(expenses):
    assert services.expense_total(services.filter_expenses()) == Decimal("4550.75")
    assert services.expense_total([]) == Decimal("0")


def test_filter_sales_by_dates_inclusive(sales):
    result = services.filter_sales(date_from=date(2026, 6, 28), date_to=date(2026, 7, 1))
    assert set(result) == {sales[0], sales[1]}


def test_sales_totals(sales):
    # 60 × 50 + 20 × 45,55 + 150 × 12 = 3000 + 911 + 1800
    result = services.sales_totals(services.filter_sales())
    assert result == {"weight_kg": Decimal("230"), "revenue": Decimal("5711.00")}


def test_sales_totals_sums_rounded_revenues(make_sale, cherry):
    make_sale(cherry, date(2026, 1, 1), "3.33", "3.33")  # 11,0889 → 11,09
    make_sale(cherry, date(2026, 1, 2), "3.33", "3.33")
    assert services.sales_totals(services.filter_sales())["revenue"] == Decimal("22.18")


@pytest.fixture
def demo_orchard(db):
    create_demo_orchard()


DEMO_TODAY = date(2026, 11, 27)


def test_create_demo_finance(demo_orchard, owner):
    created = services.create_demo_finance(owner, today=DEMO_TODAY)
    assert created == {"expenses": Expense.objects.count(), "sales": Sale.objects.count()}
    assert Sale.objects.filter(date__year=2025).exists()
    for record in [*Expense.objects.all(), *Sale.objects.all()]:
        assert date(2025, 1, 1) <= record.date <= DEMO_TODAY
        assert record.created_by == owner


def test_demo_expenses_by_season(demo_orchard, owner):
    services.create_demo_finance(owner, today=DEMO_TODAY)
    months = {
        ExpenseCategory.FERTILIZERS: range(3, 6),
        ExpenseCategory.CHEMICALS: range(5, 9),
        ExpenseCategory.FUEL: range(6, 11),
        ExpenseCategory.LABOR: range(6, 11),
    }
    for expense in Expense.objects.all():
        if expense.category in months:
            assert expense.date.month in months[expense.category]
    assert Expense.objects.filter(category=ExpenseCategory.EQUIPMENT, date__year=2026).count() == 1


def test_create_demo_finance_is_idempotent(demo_orchard, owner):
    services.create_demo_finance(owner, today=DEMO_TODAY)
    counts = Expense.objects.count(), Sale.objects.count()
    created = services.create_demo_finance(owner, today=date(2026, 11, 28))
    assert created == {"expenses": 0, "sales": 0}
    assert (Expense.objects.count(), Sale.objects.count()) == counts


def test_create_demo_finance_skips_future_dates(demo_orchard, owner):
    today = date(2026, 7, 1)
    services.create_demo_finance(owner, today=today)
    assert Sale.objects.filter(date__year=2026).exists()
    assert not Expense.objects.filter(date__gt=today).exists()
    assert not Sale.objects.filter(date__gt=today).exists()
