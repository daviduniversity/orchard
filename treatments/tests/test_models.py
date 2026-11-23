from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from treatments.models import Product, ProductKind, Treatment, Unit


def build_treatment(planting, product, user, **kwargs):
    data = {
        "planting": planting,
        "product": product,
        "created_by": user,
        "date": timezone.localdate(),
        "dose": Decimal("1.5"),
    }
    data.update(kwargs)
    return Treatment(**data)


# --- Препарат -------------------------------------------------------------


def test_product_name_unique(fungicide):
    with pytest.raises(IntegrityError):
        Product.objects.create(
            name="Хорус", kind=ProductKind.OTHER, unit=Unit.LITER, waiting_period_days=1
        )


def test_product_waiting_period_negative_validation(db):
    product = Product(name="X", kind=ProductKind.OTHER, unit=Unit.LITER, waiting_period_days=-1)
    with pytest.raises(ValidationError) as exc:
        product.full_clean()
    assert "waiting_period_days" in exc.value.message_dict


def test_product_waiting_period_negative_rejected_by_db(db):
    with pytest.raises(IntegrityError), transaction.atomic():
        Product.objects.create(
            name="X", kind=ProductKind.OTHER, unit=Unit.LITER, waiting_period_days=-1
        )


def test_product_zero_waiting_period_is_valid(db):
    Product(name="X", kind=ProductKind.OTHER, unit=Unit.LITER, waiting_period_days=0).full_clean()


def test_product_invalid_choices(db):
    product = Product(name="X", kind="poison", unit="t", waiting_period_days=1)
    with pytest.raises(ValidationError) as exc:
        product.full_clean()
    assert {"kind", "unit"} <= set(exc.value.message_dict)


# --- Обробка --------------------------------------------------------------


@pytest.mark.parametrize("dose", [Decimal("0"), Decimal("-1")])
def test_treatment_dose_must_be_positive(plantings, fungicide, agronomist, dose):
    with pytest.raises(ValidationError) as exc:
        build_treatment(plantings[0], fungicide, agronomist, dose=dose).full_clean()
    assert "dose" in exc.value.message_dict


def test_treatment_dose_zero_rejected_by_db(plantings, fungicide, agronomist):
    with pytest.raises(IntegrityError), transaction.atomic():
        build_treatment(plantings[0], fungicide, agronomist, dose=Decimal("0")).save()


def test_treatment_date_in_future_invalid(plantings, fungicide, agronomist):
    tomorrow = timezone.localdate() + timedelta(days=1)
    with pytest.raises(ValidationError) as exc:
        build_treatment(plantings[0], fungicide, agronomist, date=tomorrow).full_clean()
    assert "Дата не може бути в майбутньому." in exc.value.message_dict["date"]


def test_treatment_date_today_and_past_valid(plantings, fungicide, agronomist):
    today = timezone.localdate()
    build_treatment(plantings[0], fungicide, agronomist, date=today).full_clean()
    build_treatment(
        plantings[0], fungicide, agronomist, date=today - timedelta(days=100)
    ).full_clean()


def test_product_in_use_cannot_be_deleted(plantings, fungicide, make_treatment):
    make_treatment(plantings[0], fungicide, timezone.localdate())
    with pytest.raises(ProtectedError):
        fungicide.delete()


def test_planting_with_treatments_cannot_be_deleted(plantings, fungicide, make_treatment):
    make_treatment(plantings[0], fungicide, timezone.localdate())
    with pytest.raises(ProtectedError):
        plantings[0].delete()


@pytest.mark.parametrize(
    "dose, expected", [("640.500", "640,5 г"), ("100", "100 г"), ("0.025", "0,025 г")]
)
def test_dose_display(fungicide, dose, expected):
    assert Treatment(product=fungicide, dose=Decimal(dose)).dose_display == expected
