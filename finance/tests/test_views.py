from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse

from finance.models import Expense, ExpenseCategory, Sale

LIST_URLS = ["finance:expense_list", "finance:sale_list"]
FORM_URLS = ["finance:expense_create", "finance:sale_create"]


def expense_post(**kwargs):
    data = {
        "date": "2026-05-01",
        "category": ExpenseCategory.FUEL,
        "amount": "1234.50",
        "description": "Дизель",
    }
    data.update(kwargs)
    return data


def sale_post(variety, **kwargs):
    data = {
        "date": "2026-06-01",
        "variety": variety.pk,
        "weight_kg": "100",
        "price_per_kg": "45.50",
        "buyer": "",
    }
    data.update(kwargs)
    return data


# --- Доступ ---------------------------------------------------------------


@pytest.mark.parametrize("url_name", LIST_URLS + FORM_URLS)
def test_pages_require_login(client, db, url_name):
    response = client.get(reverse(url_name))
    assert response.status_code == 302
    assert reverse("login") in response.url


@pytest.mark.parametrize("url_name", LIST_URLS + FORM_URLS)
def test_pages_open_for_owner(client, owner, url_name):
    client.force_login(owner)
    assert client.get(reverse(url_name)).status_code == 200


@pytest.mark.parametrize("url_name", LIST_URLS + FORM_URLS)
def test_agronomist_gets_403(client, agronomist, url_name):
    client.force_login(agronomist)
    assert client.get(reverse(url_name)).status_code == 403


def test_agronomist_cannot_edit_or_delete(client, agronomist, expenses, sales):
    client.force_login(agronomist)
    for name, obj in [("expense", expenses[0]), ("sale", sales[0])]:
        assert client.get(reverse(f"finance:{name}_update", args=[obj.pk])).status_code == 403
        assert client.post(reverse(f"finance:{name}_delete", args=[obj.pk])).status_code == 403
    assert Expense.objects.count() == 4 and Sale.objects.count() == 3


def test_agronomist_cannot_post(client, agronomist, cherry):
    client.force_login(agronomist)
    assert client.post(reverse("finance:expense_create"), expense_post()).status_code == 403
    assert client.post(reverse("finance:sale_create"), sale_post(cherry)).status_code == 403
    assert not Expense.objects.exists() and not Sale.objects.exists()


# --- Витрати --------------------------------------------------------------


def test_expense_list_shows_rows_and_total(client, owner, expenses):
    client.force_login(owner)
    response = client.get(reverse("finance:expense_list"))
    html = response.content.decode()
    for text in ("01.03.2026", "Пальне", "Засоби захисту рослин", "Фунгіцид", "2500,50", "Власник"):
        assert text in html
    assert response.context["total"] == Decimal("4550.75")
    assert "4550,75" in html


def test_expense_filter_htmx_returns_table_only(client, owner, expenses):
    client.force_login(owner)
    response = client.get(
        reverse("finance:expense_list"), {"category": "fuel"}, HTTP_HX_REQUEST="true"
    )
    html = response.content.decode()
    assert html.lstrip().startswith('<div id="expense-table">')
    assert "<html" not in html
    assert "Фунгіцид" not in html
    assert response.context["total"] == Decimal("1300.25")


def test_expense_filter_by_dates(client, owner, expenses):
    client.force_login(owner)
    response = client.get(
        reverse("finance:expense_list"), {"date_from": "2026-04-01", "date_to": "2026-04-30"}
    )
    assert list(response.context["expenses"]) == [expenses[2], expenses[1]]


def test_create_expense_sets_author(client, owner):
    client.force_login(owner)
    response = client.post(reverse("finance:expense_create"), expense_post())
    assert response.status_code == 302
    expense = Expense.objects.get()
    assert expense.created_by == owner
    assert expense.amount == Decimal("1234.50")


def test_create_expense_with_zero_amount_shows_error(client, owner):
    client.force_login(owner)
    response = client.post(reverse("finance:expense_create"), expense_post(amount="0"))
    assert response.status_code == 200
    assert "amount" in response.context["form"].errors
    assert not Expense.objects.exists()


def test_update_expense_keeps_author(client, owner, django_user_model, make_expense):
    other = django_user_model.objects.create_user("o2@test.com", "x", full_name="Інший", role="owner")
    expense = make_expense(date(2026, 1, 1), created_by=other)
    client.force_login(owner)
    response = client.post(
        reverse("finance:expense_update", args=[expense.pk]), expense_post(amount="99")
    )
    assert response.status_code == 302
    expense.refresh_from_db()
    assert expense.amount == Decimal("99") and expense.created_by == other


def test_delete_expense(client, owner, expenses):
    client.force_login(owner)
    response = client.post(reverse("finance:expense_delete", args=[expenses[0].pk]))
    assert response.status_code == 302
    assert Expense.objects.count() == 3


# --- Реалізація -----------------------------------------------------------


def test_sale_list_shows_revenue_and_totals(client, owner, sales):
    client.force_login(owner)
    response = client.get(reverse("finance:sale_list"))
    html = response.content.decode()
    for text in ("28.06.2026", "Регіна", "45,55", "911,00", "ТОВ «Тест»", "Голден Делішес"):
        assert text in html
    assert response.context["totals"] == {"weight_kg": Decimal("230"), "revenue": Decimal("5711.00")}
    assert "5711,00" in html


def test_sale_filter_htmx_returns_table_only(client, owner, sales):
    client.force_login(owner)
    response = client.get(
        reverse("finance:sale_list"), {"date_from": "2026-09-01"}, HTTP_HX_REQUEST="true"
    )
    html = response.content.decode()
    assert html.lstrip().startswith('<div id="sale-table">')
    assert list(response.context["sales"]) == [sales[2]]


def test_create_sale_sets_author(client, owner, cherry):
    client.force_login(owner)
    response = client.post(reverse("finance:sale_create"), sale_post(cherry))
    assert response.status_code == 302
    sale = Sale.objects.get()
    assert sale.created_by == owner
    assert sale.revenue == Decimal("4550.00")


@pytest.mark.parametrize("field,value", [("weight_kg", "0"), ("price_per_kg", "-1")])
def test_create_sale_invalid_values(client, owner, cherry, field, value):
    client.force_login(owner)
    response = client.post(reverse("finance:sale_create"), sale_post(cherry, **{field: value}))
    assert response.status_code == 200
    assert field in response.context["form"].errors
    assert not Sale.objects.exists()


def test_update_and_delete_sale(client, owner, sales, apple):
    client.force_login(owner)
    sale = sales[0]
    response = client.post(reverse("finance:sale_update", args=[sale.pk]), sale_post(apple))
    assert response.status_code == 302
    sale.refresh_from_db()
    assert sale.variety == apple
    client.post(reverse("finance:sale_delete", args=[sale.pk]))
    assert Sale.objects.count() == 2


def test_variety_with_sales_cannot_be_deleted(client, owner, sales, cherry):
    client.force_login(owner)
    response = client.post(reverse("orchard:variety_delete", args=[cherry.pk]), follow=True)
    assert "реалізації: 2" in response.content.decode()
