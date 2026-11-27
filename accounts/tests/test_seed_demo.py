"""Властивості повного набору демо-даних (seed_demo), незалежні від дати запуску."""

from datetime import date
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command

from finance.models import Expense, Sale
from finance.services import create_demo_finance
from harvest.models import Harvest
from harvest.services import create_demo_harvests
from orchard.models import Planting
from orchard.services import create_demo_orchard
from reports.services import harvest_by_variety_year, profitability_by_variety
from treatments.models import Treatment
from treatments.services import create_demo_treatments, harvest_status_by_planting
from treatments.tests.conftest import agronomist, owner  # noqa: F401

DEMO_TODAY = date(2026, 11, 27)
YEAR = DEMO_TODAY.year


@pytest.fixture
def demo(owner, agronomist):
    create_demo_orchard()
    create_demo_treatments(author=agronomist, today=DEMO_TODAY)
    create_demo_harvests(author=agronomist, today=DEMO_TODAY)
    create_demo_finance(author=owner, today=DEMO_TODAY)


def harvested_by_variety(year):
    result = {}
    for harvest in Harvest.objects.filter(date__year=year).select_related("planting"):
        result.setdefault(harvest.planting.variety_id, []).append(harvest)
    return result


@pytest.mark.parametrize("year", [YEAR, YEAR - 1])
def test_sales_do_not_exceed_harvest(demo, year):
    harvested = harvested_by_variety(year)
    sold = {}
    for sale in Sale.objects.filter(date__year=year):
        sold[sale.variety_id] = sold.get(sale.variety_id, Decimal("0")) + sale.weight_kg
        harvests = harvested[sale.variety_id]
        assert sale.date >= min(h.date for h in harvests)
        assert sale.price_per_kg > harvests[0].rate_per_kg
    for variety_id, kg in sold.items():
        total = sum(h.weight_kg for h in harvested[variety_id])
        assert Decimal("0.7") * total <= kg <= Decimal("0.9") * total


def test_every_harvested_variety_has_sales_this_year(demo):
    sold = set(Sale.objects.filter(date__year=YEAR).values_list("variety_id", flat=True))
    assert sold == set(harvested_by_variety(YEAR))


def test_profit_is_moderately_positive(demo):
    report = profitability_by_variety(YEAR)
    assert report["net_profit"] > 0
    share = report["net_profit"] / report["revenue_total"]
    assert Decimal("0.10") <= share <= Decimal("0.25")


def test_harvest_report_shows_two_years(demo):
    assert harvest_by_variety_year()["years"] == [YEAR - 1, YEAR]


def test_blocked_and_allowed_plantings_today(demo):
    statuses = harvest_status_by_planting(list(Planting.objects.all()), DEMO_TODAY)
    allowed = [check.allowed for check in statuses.values()]
    assert True in allowed and False in allowed


def test_seed_demo_command_is_idempotent(db):
    call_command("seed_demo", stdout=StringIO())
    counts = [m.objects.count() for m in (Treatment, Harvest, Expense, Sale)]
    call_command("seed_demo", stdout=StringIO())
    assert [m.objects.count() for m in (Treatment, Harvest, Expense, Sale)] == counts
