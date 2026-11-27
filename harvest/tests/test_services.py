from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from harvest import services
from harvest.models import Harvest, Worker
from orchard.models import Planting
from orchard.services import create_demo_orchard, delete_object
from treatments.models import Product, Treatment
from treatments.services import check_harvest_allowed, create_demo_treatments


def register(planting, worker, on, user, **kwargs):
    data = {"weight_kg": Decimal("100"), "rate_per_kg": Decimal("8"), "notes": ""}
    data.update(kwargs)
    return services.register_harvest(
        planting=planting, worker=worker, date=on, created_by=user, **data
    )


@pytest.fixture
def today():
    return timezone.localdate()


@pytest.fixture
def treated(plantings, fungicide, make_treatment, today):
    """Обробка насадження 0 фунгіцидом (14 днів) 20 днів тому → safe_date = сьогодні − 6."""
    return make_treatment(plantings[0], fungicide, today - timedelta(days=20))


# --- register_harvest: правило періоду очікування ------------------------


def test_register_without_treatments(plantings, worker, agronomist, today):
    harvest = register(plantings[0], worker, today, agronomist)
    assert harvest.pk is not None
    assert harvest.created_by == agronomist
    assert Harvest.objects.count() == 1


def test_blocked_day_before_safe_date(treated, plantings, worker, agronomist, today):
    safe = today - timedelta(days=6)
    with pytest.raises(ValidationError):
        register(plantings[0], worker, safe - timedelta(days=1), agronomist)
    assert Harvest.objects.count() == 0


def test_allowed_on_safe_date(treated, plantings, worker, agronomist, today):
    safe = today - timedelta(days=6)
    harvest = register(plantings[0], worker, safe, agronomist)
    assert harvest.pk is not None


def test_block_message_has_product_treatment_date_and_safe_date(
    treated, plantings, worker, agronomist, today
):
    on = today - timedelta(days=10)
    with pytest.raises(ValidationError) as exc:
        register(plantings[0], worker, on, agronomist)
    message = exc.value.messages[0]
    assert "«Хорус»" in message
    assert f"{treated.date:%d.%m.%Y}" in message
    assert f"Збір дозволений з {today - timedelta(days=6):%d.%m.%Y}" in message
    assert "14 дн." in message


def test_blocked_for_owner_too(treated, plantings, worker, owner, today):
    with pytest.raises(ValidationError):
        register(plantings[0], worker, today - timedelta(days=7), owner)


def test_other_planting_not_blocked(treated, plantings, worker, agronomist, today):
    assert register(plantings[1], worker, today - timedelta(days=10), agronomist).pk


def test_latest_safe_date_wins(
    plantings, fungicide, fertilizer, make_treatment, worker, agronomist, today
):
    make_treatment(plantings[0], fungicide, today - timedelta(days=10))
    make_treatment(plantings[0], fertilizer, today - timedelta(days=1))
    with pytest.raises(ValidationError) as exc:
        register(plantings[0], worker, today, agronomist)
    assert "«Хорус»" in exc.value.messages[0]


def test_model_validation_runs_first(plantings, worker, agronomist, today):
    with pytest.raises(ValidationError) as exc:
        register(plantings[0], worker, today, agronomist, weight_kg=Decimal("0"))
    assert "weight_kg" in exc.value.message_dict
    with pytest.raises(ValidationError) as exc:
        register(plantings[0], worker, today + timedelta(days=1), agronomist)
    assert "date" in exc.value.message_dict


# --- register_harvest: редагування ---------------------------------------


def test_edit_with_violation_is_blocked_and_not_saved(
    treated, plantings, worker, agronomist, today
):
    harvest = register(plantings[0], worker, today, agronomist)
    with pytest.raises(ValidationError):
        register(plantings[0], worker, today - timedelta(days=7), agronomist, harvest=harvest)
    harvest.refresh_from_db()
    assert harvest.date == today


def test_edit_moving_to_blocked_planting(treated, plantings, worker, agronomist, today):
    harvest = register(plantings[1], worker, today - timedelta(days=10), agronomist)
    with pytest.raises(ValidationError):
        register(plantings[0], worker, harvest.date, agronomist, harvest=harvest)
    harvest.refresh_from_db()
    assert harvest.planting == plantings[1]


def test_edit_allowed_keeps_author(plantings, worker, worker2, agronomist, owner, today):
    harvest = register(plantings[0], worker, today, agronomist)
    edited = register(
        plantings[1], worker2, today, owner, harvest=harvest, weight_kg=Decimal("55.5")
    )
    assert edited.pk == harvest.pk
    harvest.refresh_from_db()
    assert harvest.planting == plantings[1]
    assert harvest.worker == worker2
    assert harvest.weight_kg == Decimal("55.5")
    assert harvest.created_by == agronomist
    assert Harvest.objects.count() == 1


# --- Журнал і підсумки ----------------------------------------------------


def test_filter_without_params_returns_all(journal):
    assert list(services.filter_harvests()) == [journal[3], journal[2], journal[1], journal[0]]


def test_filter_by_planting(journal, plantings):
    assert set(services.filter_harvests(planting=plantings[0])) == {journal[0], journal[1]}


def test_filter_by_worker(journal, worker2):
    assert list(services.filter_harvests(worker=worker2)) == [journal[1]]


def test_filter_by_dates_inclusive(journal):
    result = services.filter_harvests(date_from=date(2026, 5, 15), date_to=date(2026, 5, 31))
    assert set(result) == {journal[1], journal[2]}


def test_filter_combined(journal, plantings, worker):
    result = services.filter_harvests(
        planting=plantings[0], worker=worker, date_from=date(2026, 5, 1)
    )
    assert list(result) == [journal[0]]


def test_totals(journal):
    result = services.totals(services.filter_harvests())
    # 100.50 + 50 + 200 + 10.33
    assert result["weight_kg"] == Decimal("360.83")
    # 804.00 + 400.00 + 1250.00 + 72.31
    assert result["amount"] == Decimal("2526.31")


def test_totals_empty(db):
    assert services.totals(Harvest.objects.none()) == {"weight_kg": 0, "amount": 0}


# --- Виплати --------------------------------------------------------------


def test_payouts_several_workers(journal, worker, worker2):
    rows, total = services.payouts_for_period(date(2026, 5, 1), date(2026, 6, 30))
    assert [r.worker for r in rows] == [worker2, worker]  # за ПІБ: Бондар, Коваль
    assert (rows[0].harvest_count, rows[0].weight_kg, rows[0].amount) == (
        1, Decimal("50"), Decimal("400.00"),
    )
    assert (rows[1].harvest_count, rows[1].weight_kg, rows[1].amount) == (
        3, Decimal("310.83"), Decimal("2126.31"),
    )
    assert total == {
        "harvest_count": 4,
        "weight_kg": Decimal("360.83"),
        "amount": Decimal("2526.31"),
    }


def test_payouts_period_bounds_inclusive(journal, worker):
    rows, total = services.payouts_for_period(date(2026, 5, 31), date(2026, 6, 1))
    assert len(rows) == 1 and rows[0].worker == worker
    assert rows[0].harvest_count == 2
    assert total["amount"] == Decimal("1322.31")


def test_payouts_excludes_outside_period(journal, worker):
    rows, _ = services.payouts_for_period(date(2026, 5, 2), date(2026, 5, 30))
    assert [r.worker.full_name for r in rows] == ["Бондар Марія"]


def test_payouts_single_day(journal):
    rows, total = services.payouts_for_period(date(2026, 5, 1), date(2026, 5, 1))
    assert total["harvest_count"] == 1 and total["amount"] == Decimal("804.00")


def test_payouts_empty_period(journal):
    rows, total = services.payouts_for_period(date(2025, 1, 1), date(2025, 12, 31))
    assert rows == []
    assert total == {"harvest_count": 0, "weight_kg": 0, "amount": 0}


# --- Видалення ------------------------------------------------------------


def test_delete_worker_with_harvests_message(journal, worker):
    deleted, error = delete_object(worker)
    assert not deleted
    assert "збори: 3" in error
    assert Worker.objects.filter(pk=worker.pk).exists()


def test_delete_worker_without_harvests(db):
    worker = Worker.objects.create(full_name="Новий")
    assert delete_object(worker) == (True, None)


# --- Демо-дані ------------------------------------------------------------

DEMO_TODAY = date(2026, 11, 27)

MONTHS = {
    "січ": 1, "лют": 2, "берез": 3, "квіт": 4, "трав": 5, "черв": 6,
    "лип": 7, "серп": 8, "верес": 9, "жовт": 10, "листопад": 11, "груд": 12,
}


def ripening_months(text):
    """Місяці, названі в Variety.ripening_period («кінець липня» → {7})."""
    return {month for stem, month in MONTHS.items() if stem in text.lower()}


@pytest.fixture
def demo(agronomist):
    create_demo_orchard()
    create_demo_treatments(author=agronomist, today=DEMO_TODAY)
    return services.create_demo_harvests(author=agronomist, today=DEMO_TODAY)


def test_create_demo_harvests(demo):
    assert demo["workers"] == 5 and demo["skipped"] == 0
    assert demo["harvests"] == Harvest.objects.count()
    assert 15 <= Harvest.objects.filter(date__year=DEMO_TODAY.year).count() <= 20
    assert 6 <= Harvest.objects.filter(date__year=DEMO_TODAY.year - 1).count() <= 8


def test_demo_harvests_allowed_by_waiting_period(demo):
    for harvest in Harvest.objects.all():
        harvest.full_clean()
        assert check_harvest_allowed(harvest.planting, harvest.date).allowed


def test_demo_harvests_within_ripening_period(demo):
    for harvest in Harvest.objects.select_related("planting__variety"):
        months = ripening_months(harvest.planting.variety.ripening_period)
        assert months, harvest.planting.variety
        assert harvest.date.month in months


def test_demo_harvests_per_variety_count(demo):
    per_variety = {}
    for harvest in Harvest.objects.filter(date__year=DEMO_TODAY.year).select_related("planting"):
        per_variety[harvest.planting.variety_id] = per_variety.get(harvest.planting.variety_id, 0) + 1
    assert all(3 <= count <= 6 for count in per_variety.values())


def test_demo_harvest_weights_and_rates(demo):
    rates = {}
    for harvest in Harvest.objects.select_related("planting__variety"):
        assert Decimal("40") <= harvest.weight_kg <= Decimal("250")
        rates.setdefault(harvest.planting.variety.culture, set()).add(harvest.rate_per_kg)
    assert all(len(r) == 1 for r in rates.values())
    single = {culture: r.pop() for culture, r in rates.items()}
    assert single["cherry"] == max(single.values())
    assert single["apple"] == min(single.values())


def test_demo_harvests_idempotent(demo, agronomist):
    count = Harvest.objects.count()
    later = DEMO_TODAY + timedelta(days=3)
    create_demo_treatments(author=agronomist, today=later)
    created = services.create_demo_harvests(author=agronomist, today=later)
    assert created == {"workers": 0, "harvests": 0, "skipped": 0}
    assert Harvest.objects.count() == count


def test_demo_harvests_skip_future_dates(agronomist):
    today = date(2026, 7, 1)
    create_demo_orchard()
    create_demo_treatments(author=agronomist, today=today)
    services.create_demo_harvests(author=agronomist, today=today)
    current = Harvest.objects.filter(date__year=2026)
    assert current.exists()
    assert not current.filter(date__gt=today).exists()


def test_demo_harvest_blocked_by_manual_treatment_is_skipped(agronomist):
    create_demo_orchard()
    create_demo_treatments(author=agronomist, today=DEMO_TODAY)
    planting = Planting.objects.get(variety__name="Валерій Чкалов")
    # Обробка з періодом очікування 30 днів перед першим збором сорту.
    Treatment.objects.create(
        planting=planting,
        product=Product.objects.get(name="Децис Профі"),
        date=date(2026, 6, 1),
        dose="50",
        created_by=agronomist,
    )
    created = services.create_demo_harvests(author=agronomist, today=DEMO_TODAY)
    assert created["skipped"] >= 1
    assert not Harvest.objects.filter(planting=planting, date__year=2026).exists()
