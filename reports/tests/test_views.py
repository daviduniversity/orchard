import pytest
from django.urls import reverse
from django.utils import timezone

REPORT_URLS = ["reports:harvest", "reports:payouts", "reports:profitability"]


def csv_lines(response):
    assert response["Content-Type"] == "text/csv; charset=utf-8"
    assert response.content.startswith(b"\xef\xbb\xbf")  # BOM
    return response.content.decode("utf-8-sig").splitlines()


# --- Доступ ---------------------------------------------------------------


@pytest.mark.parametrize("url_name", REPORT_URLS)
def test_reports_require_login(client, db, url_name):
    response = client.get(reverse(url_name))
    assert response.status_code == 302
    assert reverse("login") in response.url


@pytest.mark.parametrize("url_name", REPORT_URLS)
def test_reports_open_for_owner(client, owner, url_name):
    client.force_login(owner)
    assert client.get(reverse(url_name)).status_code == 200


@pytest.mark.parametrize("url_name", REPORT_URLS)
@pytest.mark.parametrize("params", [{}, {"export": "csv"}])
def test_agronomist_gets_403(client, agronomist, url_name, params):
    client.force_login(agronomist)
    assert client.get(reverse(url_name), params).status_code == 403


# --- Сторінки і CSV -------------------------------------------------------


def test_harvest_report_page(client, owner, dataset):
    client.force_login(owner)
    html = client.get(reverse("reports:harvest")).content.decode()
    for text in ("2025, кг", "2026, кг", "Голден Делішес", "80,50", "380,50", "Експорт у CSV"):
        assert text in html


def test_harvest_report_csv(client, owner, dataset):
    client.force_login(owner)
    response = client.get(reverse("reports:harvest"), {"export": "csv"})
    assert response["Content-Disposition"] == 'attachment; filename="urozhai_za_sortamy.csv"'
    assert csv_lines(response) == [
        "Сорт;2025, кг;2026, кг;Усього, кг",
        "Голден Делішес;0,00;200,00;200,00",
        "Регіна;100,00;80,50;180,50",
        "Усього;100,00;280,50;380,50",
    ]


def test_payouts_report_csv(client, owner, dataset):
    client.force_login(owner)
    response = client.get(
        reverse("reports:payouts"),
        {"date_from": "2026-06-01", "date_to": "2026-06-30", "export": "csv"},
    )
    assert "vyplaty_2026-06-01_2026-06-30.csv" in response["Content-Disposition"]
    assert csv_lines(response) == [
        "Працівник;Кількість зборів;Усього кг;Сума до виплати, грн",
        "Бондар Марія;1;30,00;225,00",
        "Коваль Оксана;1;50,50;404,00",
        "Усього;2;80,50;629,00",
    ]


def test_payouts_report_default_period_is_current_year(client, owner):
    client.force_login(owner)
    form = client.get(reverse("reports:payouts")).context["form"]
    today = timezone.localdate()
    assert form.cleaned_data == {"date_from": today.replace(month=1, day=1), "date_to": today}


def test_payouts_csv_without_period_uses_default(client, owner):
    client.force_login(owner)
    response = client.get(reverse("reports:payouts"), {"export": "csv"})
    assert csv_lines(response)[-1] == "Усього;0;0,00;0,00"


def test_payouts_report_invalid_period_shows_page_not_csv(client, owner):
    client.force_login(owner)
    response = client.get(
        reverse("reports:payouts"),
        {"date_from": "2026-07-01", "date_to": "2026-06-01", "export": "csv"},
    )
    assert response["Content-Type"].startswith("text/html")
    assert "не може бути пізнішою" in response.content.decode()


def test_profitability_page_explains_formula_and_totals(client, owner, dataset):
    client.force_login(owner)
    html = client.get(reverse("reports:profitability"), {"year": 2026}).content.decode()
    assert "Як рахується" in html
    assert "не розподіляються по сортах" in html
    assert "виручка від реалізації сорту − виплати за збір цього сорту" in html
    for text in ("3282,00", "4082,00", "−3500,50", "581,50"):
        assert text in html


def test_profitability_default_year_is_current(client, owner):
    client.force_login(owner)
    response = client.get(reverse("reports:profitability"))
    assert response.context["report"]["year"] == timezone.localdate().year


def test_profitability_csv(client, owner, dataset):
    client.force_login(owner)
    response = client.get(reverse("reports:profitability"), {"year": 2025, "export": "csv"})
    assert response["Content-Disposition"] == 'attachment; filename="prybutkovist_2025.csv"'
    assert csv_lines(response) == [
        "Сорт;Виручка, грн;Виплати за збір, грн;Результат, грн",
        "Регіна;3600,00;800,00;2800,00",
        "Усього за сортами;3600,00;800,00;2800,00",
        "Загальні витрати;;;-999,00",
        "Прибуток за рік;;;1801,00",
    ]


def test_profitability_unknown_year_shows_error(client, owner, dataset):
    client.force_login(owner)
    response = client.get(reverse("reports:profitability"), {"year": 1999, "export": "csv"})
    assert response["Content-Type"].startswith("text/html")
    assert "report" not in response.context
