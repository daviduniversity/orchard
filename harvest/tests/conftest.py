from datetime import date
from decimal import Decimal

import pytest

from harvest.models import Harvest, Worker
from orchard.tests.conftest import apple, cherry, plantings, plot, plot2  # noqa: F401
from treatments.tests.conftest import (  # noqa: F401
    agronomist,
    fertilizer,
    fungicide,
    insecticide,
    make_treatment,
    owner,
)


@pytest.fixture
def worker(db):
    return Worker.objects.create(full_name="Коваль Оксана", phone="+380501112233")


@pytest.fixture
def worker2(db):
    return Worker.objects.create(full_name="Бондар Марія")


@pytest.fixture
def make_harvest(agronomist):
    """Створює збір напряму (без перевірки правила), для тестів журналу й виплат."""

    def make(planting, worker, on, weight="100", rate="8", **kwargs):
        return Harvest.objects.create(
            planting=planting,
            worker=worker,
            date=on,
            weight_kg=Decimal(weight),
            rate_per_kg=Decimal(rate),
            created_by=kwargs.pop("created_by", agronomist),
            **kwargs,
        )

    return make


@pytest.fixture
def journal(plantings, worker, worker2, make_harvest):
    """Чотири збори у травні–червні 2026 від двох працівників."""
    return [
        make_harvest(plantings[0], worker, date(2026, 5, 1), "100.50", "8.00"),
        make_harvest(plantings[0], worker2, date(2026, 5, 15), "50", "8.00"),
        make_harvest(plantings[1], worker, date(2026, 5, 31), "200", "6.25"),
        make_harvest(plantings[2], worker, date(2026, 6, 1), "10.33", "7.00"),
    ]
