from decimal import Decimal

import pytest

from accounts.models import Role, User
from orchard.tests.conftest import apple, cherry, plantings, plot, plot2  # noqa: F401
from treatments.models import Product, ProductKind, Treatment, Unit


@pytest.fixture
def owner(db):
    return User.objects.create_user("owner@test.com", "x", full_name="Власник", role=Role.OWNER)


@pytest.fixture
def agronomist(db):
    return User.objects.create_user("agro@test.com", "x", full_name="Агроном", role=Role.AGRONOMIST)


@pytest.fixture
def fungicide(db):
    """Препарат із періодом очікування 14 днів."""
    return Product.objects.create(
        name="Хорус", kind=ProductKind.FUNGICIDE, unit=Unit.GRAM, waiting_period_days=14
    )


@pytest.fixture
def insecticide(db):
    """Препарат із періодом очікування 30 днів."""
    return Product.objects.create(
        name="Децис", kind=ProductKind.INSECTICIDE, unit=Unit.MILLILITER, waiting_period_days=30
    )


@pytest.fixture
def fertilizer(db):
    """Препарат без періоду очікування."""
    return Product.objects.create(
        name="Карбамід", kind=ProductKind.FERTILIZER, unit=Unit.KILOGRAM, waiting_period_days=0
    )


@pytest.fixture
def make_treatment(agronomist):
    def make(planting, product, on, dose="1", **kwargs):
        return Treatment.objects.create(
            planting=planting,
            product=product,
            date=on,
            dose=Decimal(dose),
            created_by=kwargs.pop("created_by", agronomist),
            **kwargs,
        )

    return make

