from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from finance.tests.conftest import make_expense, make_sale  # noqa: F401
from harvest.tests.conftest import (  # noqa: F401
    agronomist,
    apple,
    cherry,
    fungicide,
    make_harvest,
    make_treatment,
    owner,
    plantings,
    plot,
    plot2,
    worker,
)

FINANCE_LABELS = ["Виплати працівникам за", "Витрати за", "Виручка за"]


@pytest.fixture
def current_year_data(plantings, cherry, worker, fungicide, make_harvest, make_sale, make_expense, make_treatment):
    today = timezone.localdate()
    make_treatment(plantings[0], fungicide, today, notes="")
    make_harvest(plantings[1], worker, today, "120", "5")  # 600,00
    make_sale(cherry, today, "10", "40")  # 400,00
    make_expense(today, "250.00")
    # Минулий рік не враховується.
    last_year = today.replace(year=today.year - 1, day=1)
    make_harvest(plantings[1], worker, last_year, "999", "1")
    make_expense(last_year, "999")


def test_dashboard_for_agronomist(client, agronomist, current_year_data):
    client.force_login(agronomist)
    response = client.get(reverse("dashboard"))
    assert response.status_code == 200
    stats = response.context["stats"]
    assert stats["total_trees"] == 180
    assert stats["harvest_kg"] == Decimal("120")
    assert stats["blocked_plantings"] == 1
    assert len(stats["latest_treatments"]) == 1
    html = response.content.decode()
    for text in ("Усього дерев", "180", "120,00", "Насаджень із забороненим збором", "Хорус"):
        assert text in html
    assert "finance" not in response.context
    for label in FINANCE_LABELS:
        assert label not in html


def test_dashboard_for_owner_shows_finance(client, owner, current_year_data):
    client.force_login(owner)
    response = client.get(reverse("dashboard"))
    assert response.status_code == 200
    assert response.context["finance"] == {
        "payouts": Decimal("600.00"),
        "expenses": Decimal("250.00"),
        "revenue": Decimal("400.00"),
    }
    html = response.content.decode()
    for label in FINANCE_LABELS:
        assert label in html
    for value in ("600,00", "250,00", "400,00"):
        assert value in html


def test_dashboard_empty_database(client, agronomist):
    client.force_login(agronomist)
    html = client.get(reverse("dashboard")).content.decode()
    assert "Обробок ще немає." in html


def test_dashboard_latest_treatments_limited_to_five(client, agronomist, plantings, fungicide, make_treatment):
    today = timezone.localdate()
    for days in range(7):
        make_treatment(plantings[0], fungicide, today - timedelta(days=days))
    client.force_login(agronomist)
    latest = client.get(reverse("dashboard")).context["stats"]["latest_treatments"]
    assert [t.date for t in latest] == [today - timedelta(days=d) for d in range(5)]
