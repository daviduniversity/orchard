from datetime import date
from decimal import Decimal

import pytest

from finance.models import Expense, ExpenseCategory, Sale
from orchard.tests.conftest import apple, cherry, plantings, plot, plot2  # noqa: F401
from treatments.tests.conftest import agronomist, owner  # noqa: F401


@pytest.fixture
def make_expense(owner):
    def make(on, amount="100", category=ExpenseCategory.OTHER, description="Витрата", **kwargs):
        return Expense.objects.create(
            date=on,
            category=category,
            amount=Decimal(amount),
            description=description,
            created_by=kwargs.pop("created_by", owner),
            **kwargs,
        )

    return make


@pytest.fixture
def make_sale(owner):
    def make(variety, on, weight="100", price="10", buyer="", **kwargs):
        return Sale.objects.create(
            variety=variety,
            date=on,
            weight_kg=Decimal(weight),
            price_per_kg=Decimal(price),
            buyer=buyer,
            created_by=kwargs.pop("created_by", owner),
            **kwargs,
        )

    return make


@pytest.fixture
def expenses(make_expense):
    """Чотири витрати 2026 року в трьох категоріях."""
    return [
        make_expense(date(2026, 3, 1), "1000.00", ExpenseCategory.FUEL, "Пальне, березень"),
        make_expense(date(2026, 4, 15), "2500.50", ExpenseCategory.CHEMICALS, "Фунгіцид"),
        make_expense(date(2026, 4, 30), "300.25", ExpenseCategory.FUEL, "Пальне, квітень"),
        make_expense(date(2026, 6, 1), "750.00", ExpenseCategory.FERTILIZERS, "Карбамід"),
    ]


@pytest.fixture
def sales(make_sale, cherry, apple):
    """Три продажі 2026 року."""
    return [
        make_sale(cherry, date(2026, 6, 28), "60", "50.00", "ТОВ «Тест»"),
        make_sale(cherry, date(2026, 7, 1), "20", "45.55"),
        make_sale(apple, date(2026, 9, 20), "150", "12.00", "ФОП Іванов"),
    ]
