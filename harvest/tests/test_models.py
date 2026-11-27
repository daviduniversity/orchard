from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from harvest.models import Harvest, Worker


def build_harvest(planting, worker, user, **kwargs):
    data = {
        "planting": planting,
        "worker": worker,
        "created_by": user,
        "date": timezone.localdate(),
        "weight_kg": Decimal("120.50"),
        "rate_per_kg": Decimal("8.00"),
    }
    data.update(kwargs)
    return Harvest(**data)


# --- Працівник ------------------------------------------------------------


def test_worker_defaults(db):
    worker = Worker(full_name="Іваненко Петро")
    worker.full_clean()
    worker.save()
    assert worker.is_active is True
    assert worker.phone == ""
    assert str(worker) == "Іваненко Петро"


def test_worker_full_name_required(db):
    with pytest.raises(ValidationError) as exc:
        Worker(full_name="").full_clean()
    assert "full_name" in exc.value.message_dict


# --- Збір -----------------------------------------------------------------


def test_valid_harvest(plantings, worker, agronomist):
    build_harvest(plantings[0], worker, agronomist).full_clean()


@pytest.mark.parametrize("weight", ["0", "-1"])
def test_weight_must_be_positive_validation(plantings, worker, agronomist, weight):
    harvest = build_harvest(plantings[0], worker, agronomist, weight_kg=Decimal(weight))
    with pytest.raises(ValidationError) as exc:
        harvest.full_clean()
    assert "weight_kg" in exc.value.message_dict


@pytest.mark.parametrize("weight", ["0", "-1"])
def test_weight_must_be_positive_db(plantings, worker, agronomist, weight):
    harvest = build_harvest(plantings[0], worker, agronomist, weight_kg=Decimal(weight))
    with pytest.raises(IntegrityError), transaction.atomic():
        harvest.save()


def test_rate_negative_validation(plantings, worker, agronomist):
    harvest = build_harvest(plantings[0], worker, agronomist, rate_per_kg=Decimal("-0.01"))
    with pytest.raises(ValidationError) as exc:
        harvest.full_clean()
    assert "rate_per_kg" in exc.value.message_dict


def test_rate_negative_db(plantings, worker, agronomist):
    harvest = build_harvest(plantings[0], worker, agronomist, rate_per_kg=Decimal("-1"))
    with pytest.raises(IntegrityError), transaction.atomic():
        harvest.save()


def test_rate_zero_is_valid(plantings, worker, agronomist):
    build_harvest(plantings[0], worker, agronomist, rate_per_kg=Decimal("0")).full_clean()


def test_date_in_future_invalid(plantings, worker, agronomist):
    harvest = build_harvest(
        plantings[0], worker, agronomist, date=timezone.localdate() + timedelta(days=1)
    )
    with pytest.raises(ValidationError) as exc:
        harvest.full_clean()
    assert "date" in exc.value.message_dict


def test_amount(plantings, worker, agronomist):
    harvest = build_harvest(
        plantings[0], worker, agronomist, weight_kg=Decimal("120.50"), rate_per_kg=Decimal("8.25")
    )
    assert harvest.amount == Decimal("994.13")  # 994.125 округлюється вгору


def test_amount_zero_rate(plantings, worker, agronomist):
    harvest = build_harvest(plantings[0], worker, agronomist, rate_per_kg=Decimal("0"))
    assert harvest.amount == Decimal("0.00")


def test_worker_with_harvests_protected(plantings, worker, agronomist):
    build_harvest(plantings[0], worker, agronomist).save()
    with pytest.raises(ProtectedError):
        worker.delete()


def test_planting_with_harvests_protected(plantings, worker, agronomist):
    build_harvest(plantings[0], worker, agronomist).save()
    with pytest.raises(ProtectedError):
        plantings[0].delete()


def test_str(plantings, worker, agronomist):
    harvest = build_harvest(plantings[0], worker, agronomist, date=timezone.localdate())
    assert "Коваль Оксана" in str(harvest)
    assert "120.50 кг" in str(harvest)
