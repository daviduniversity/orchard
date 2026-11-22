from decimal import Decimal

import pytest

from orchard.models import Culture, Planting, Plot, Variety


@pytest.fixture
def plot(db):
    return Plot.objects.create(name="Північна", area_ha=Decimal("2.50"))


@pytest.fixture
def plot2(db):
    return Plot.objects.create(name="Південна", area_ha=Decimal("1.20"))


@pytest.fixture
def cherry(db):
    return Variety.objects.create(name="Регіна", culture=Culture.CHERRY, ripening_period="липень")


@pytest.fixture
def apple(db):
    return Variety.objects.create(
        name="Голден Делішес", culture=Culture.APPLE, ripening_period="вересень"
    )


@pytest.fixture
def plantings(plot, plot2, cherry, apple):
    """Три насадження: черешня і яблуня на «Північній», черешня на «Південній»."""
    return [
        Planting.objects.create(plot=plot, variety=cherry, planting_year=2015, tree_count=100),
        Planting.objects.create(plot=plot, variety=apple, planting_year=2018, tree_count=50),
        Planting.objects.create(plot=plot2, variety=cherry, planting_year=2020, tree_count=30),
    ]
