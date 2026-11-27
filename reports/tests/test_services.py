from datetime import date, timedelta
from decimal import Decimal

from reports import services

D = Decimal


# --- Урожай за сортами і роками -------------------------------------------


def test_harvest_by_variety_year(dataset, cherry, apple):
    report = services.harvest_by_variety_year()
    assert report["years"] == [2025, 2026]
    assert [(r.variety, r.by_year, r.total) for r in report["rows"]] == [
        (apple, [D("0"), D("200")], D("200")),
        (cherry, [D("100"), D("80.5")], D("180.5")),
    ]
    assert report["year_totals"] == [D("100"), D("280.5")]
    assert report["total"] == D("380.5")


def test_harvest_by_variety_year_empty(db):
    assert services.harvest_by_variety_year() == {
        "years": [], "rows": [], "year_totals": [], "total": D("0"),
    }


# --- Прибутковість --------------------------------------------------------


def test_profitability_2026(dataset, cherry, apple):
    report = services.profitability_by_variety(2026)
    rows = [(r.variety, r.revenue, r.harvest_cost, r.profit) for r in report["rows"]]
    assert rows == [
        (apple, D("1800.00"), D("1000.00"), D("800.00")),
        (cherry, D("3911.00"), D("629.00"), D("3282.00")),
    ]
    assert report["revenue_total"] == D("5711.00")
    assert report["harvest_cost_total"] == D("1629.00")
    assert report["gross_profit"] == D("4082.00")
    assert report["expenses"] == D("3500.50")
    assert report["net_profit"] == D("581.50")


def test_profitability_2025_uses_only_that_year(dataset, cherry):
    report = services.profitability_by_variety(2025)
    assert [(r.variety, r.revenue, r.harvest_cost) for r in report["rows"]] == [
        (cherry, D("3600.00"), D("800.00")),
    ]
    assert report["expenses"] == D("999.00")
    assert report["net_profit"] == D("1801.00")


def test_profitability_includes_variety_with_only_sales_or_only_harvests(
    plantings, cherry, apple, worker, make_harvest, make_sale
):
    make_sale(cherry, date(2026, 7, 1), "10", "50")
    make_harvest(plantings[1], worker, date(2026, 9, 1), "10", "5")
    rows = services.profitability_by_variety(2026)["rows"]
    assert [(r.variety, r.revenue, r.harvest_cost, r.profit) for r in rows] == [
        (apple, D("0"), D("50.00"), D("-50.00")),
        (cherry, D("500.00"), D("0"), D("500.00")),
    ]


def test_profitability_empty_year(dataset):
    report = services.profitability_by_variety(2020)
    assert report["rows"] == []
    assert report["net_profit"] == D("0")


def test_available_years(dataset):
    assert services.available_years(today=date(2027, 1, 1)) == [2027, 2026, 2025]


def test_available_years_without_data(db):
    assert services.available_years(today=date(2026, 5, 1)) == [2026]


# --- CSV ------------------------------------------------------------------


def lines(content):
    assert content.startswith("﻿")
    return content[1:].splitlines()


def test_format_number():
    assert services.format_number(D("1234.5")) == "1234,50"
    assert services.format_number(D("-3")) == "-3,00"


def test_build_csv_quotes_delimiter():
    assert lines(services.build_csv(["А", "Б"], [["x;y", 1]])) == ["А;Б", '"x;y";1']


def test_harvest_csv(dataset):
    content = services.harvest_by_variety_year_csv(services.harvest_by_variety_year())
    assert lines(content) == [
        "Сорт;2025, кг;2026, кг;Усього, кг",
        "Голден Делішес;0,00;200,00;200,00",
        "Регіна;100,00;80,50;180,50",
        "Усього;100,00;280,50;380,50",
    ]


def test_payouts_csv(dataset):
    from harvest.services import payouts_for_period

    rows, total = payouts_for_period(date(2026, 1, 1), date(2026, 12, 31))
    assert lines(services.payouts_csv(rows, total)) == [
        "Працівник;Кількість зборів;Усього кг;Сума до виплати, грн",
        "Бондар Марія;1;30,00;225,00",
        "Коваль Оксана;2;250,50;1404,00",
        "Усього;3;280,50;1629,00",
    ]


def test_profitability_csv(dataset):
    content = services.profitability_csv(services.profitability_by_variety(2026))
    assert lines(content) == [
        "Сорт;Виручка, грн;Виплати за збір, грн;Результат, грн",
        "Голден Делішес;1800,00;1000,00;800,00",
        "Регіна;3911,00;629,00;3282,00",
        "Усього за сортами;5711,00;1629,00;4082,00",
        "Загальні витрати;;;-3500,50",
        "Прибуток за рік;;;581,50",
    ]


# --- Дашборд --------------------------------------------------------------


def test_dashboard_stats(dataset, plantings, fungicide, fertilizer, make_treatment):
    today = date(2026, 11, 27)
    # Насадження 0: фунгіцид (14 дн.) 3 дні тому — збір заборонений.
    # Насадження 1: добриво без періоду очікування — дозволений. Насадження 2 без обробок.
    make_treatment(plantings[0], fungicide, today - timedelta(days=3))
    for days in range(1, 6):
        make_treatment(plantings[1], fertilizer, today - timedelta(days=days * 10))
    stats = services.dashboard_stats(today=today)
    assert stats["year"] == 2026
    assert stats["total_trees"] == 180
    assert stats["harvest_kg"] == D("280.5")
    assert stats["blocked_plantings"] == 1
    latest = stats["latest_treatments"]
    assert len(latest) == 5
    assert latest[0].date == today - timedelta(days=3)
    assert [t.date for t in latest] == sorted((t.date for t in latest), reverse=True)
    assert today - timedelta(days=50) not in [t.date for t in latest]


def test_dashboard_stats_empty(db):
    stats = services.dashboard_stats(today=date(2026, 1, 1))
    assert stats["total_trees"] == 0
    assert stats["harvest_kg"] == D("0")
    assert stats["blocked_plantings"] == 0
    assert stats["latest_treatments"] == []


def test_finance_stats(dataset):
    assert services.finance_stats(2026) == {
        "payouts": D("1629.00"),
        "expenses": D("3500.50"),
        "revenue": D("5711.00"),
    }
    assert services.finance_stats(2025) == {
        "payouts": D("800.00"),
        "expenses": D("999.00"),
        "revenue": D("3600.00"),
    }
