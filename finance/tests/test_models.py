from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError

from finance.models import Expense, ExpenseCategory, Sale


def test_expense_categories():
    assert [value for value, _ in ExpenseCategory.choices] == [
        "fertilizers", "chemicals", "fuel", "equipment", "labor", "other",
    ]


def test_sale_revenue(make_sale, cherry):
    assert make_sale(cherry, date(2026, 6, 1), "60", "50.00").revenue == Decimal("3000.00")


def test_sale_revenue_is_rounded_to_cents(make_sale, cherry):
    assert make_sale(cherry, date(2026, 6, 1), "3.33", "3.33").revenue == Decimal("11.09")


def test_sale_with_zero_price_is_allowed(make_sale, cherry):
    sale = make_sale(cherry, date(2026, 6, 1), "10", "0")
    sale.full_clean()
    assert sale.revenue == Decimal("0.00")


@pytest.mark.parametrize("amount", ["0", "-5"])
def test_expense_amount_must_be_positive_in_validation(owner, amount):
    expense = Expense(
        date=date(2026, 1, 1), category=ExpenseCategory.FUEL, amount=Decimal(amount),
        description="x", created_by=owner,
    )
    with pytest.raises(ValidationError) as exc:
        expense.full_clean()
    assert "amount" in exc.value.message_dict


@pytest.mark.parametrize("amount", ["0", "-5"])
def test_expense_amount_constraint_in_db(make_expense, amount):
    with pytest.raises(IntegrityError):
        make_expense(date(2026, 1, 1), amount)


def test_expense_description_is_required(owner):
    expense = Expense(
        date=date(2026, 1, 1), category=ExpenseCategory.FUEL, amount=Decimal("1"),
        description="", created_by=owner,
    )
    with pytest.raises(ValidationError) as exc:
        expense.full_clean()
    assert "description" in exc.value.message_dict


@pytest.mark.parametrize("weight", ["0", "-1"])
def test_sale_weight_constraint_in_db(make_sale, cherry, weight):
    with pytest.raises(IntegrityError):
        make_sale(cherry, date(2026, 1, 1), weight, "10")


def test_sale_price_constraint_in_db(make_sale, cherry):
    with pytest.raises(IntegrityError):
        make_sale(cherry, date(2026, 1, 1), "10", "-0.01")


def test_sale_validation_messages(owner, cherry):
    sale = Sale(
        date=date(2026, 1, 1), variety=cherry, weight_kg=Decimal("0"),
        price_per_kg=Decimal("-1"), created_by=owner,
    )
    with pytest.raises(ValidationError) as exc:
        sale.full_clean()
    assert {"weight_kg", "price_per_kg"} <= set(exc.value.message_dict)


def test_sale_buyer_is_optional(owner, cherry):
    Sale(
        date=date(2026, 1, 1), variety=cherry, weight_kg=Decimal("1"),
        price_per_kg=Decimal("1"), created_by=owner,
    ).full_clean()


def test_variety_with_sales_is_protected(make_sale, cherry):
    make_sale(cherry, date(2026, 1, 1))
    with pytest.raises(ProtectedError):
        cherry.delete()


def test_str(make_expense, make_sale, cherry):
    expense = make_expense(date(2026, 3, 1), "1000.00", ExpenseCategory.FUEL)
    assert str(expense) == "01.03.2026: Пальне — 1000.00 грн"
    assert str(make_sale(cherry, date(2026, 6, 1), "60")) == "01.06.2026: Регіна — 60 кг"
