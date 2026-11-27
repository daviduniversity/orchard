from datetime import date, timedelta

import pytest

from orchard.models import Planting
from orchard.services import create_demo_orchard, delete_object
from treatments import services
from treatments.models import Product, Treatment

JUNE_1 = date(2026, 6, 1)


# --- safe_harvest_date ----------------------------------------------------


def test_safe_date_none_without_treatments(plantings):
    assert services.safe_harvest_date(plantings[0]) is None


def test_safe_date_single_treatment(plantings, fungicide, make_treatment):
    make_treatment(plantings[0], fungicide, JUNE_1)
    assert services.safe_harvest_date(plantings[0]) == date(2026, 6, 15)


def test_safe_date_is_max_over_products(plantings, fungicide, insecticide, make_treatment):
    # Пізніша обробка з коротшим періодом не скасовує давнішу з довшим.
    make_treatment(plantings[0], insecticide, JUNE_1)  # 01.07
    make_treatment(plantings[0], fungicide, date(2026, 6, 10))  # 24.06
    assert services.safe_harvest_date(plantings[0]) == date(2026, 7, 1)


def test_safe_date_ignores_other_plantings(plantings, insecticide, make_treatment):
    make_treatment(plantings[1], insecticide, JUNE_1)
    assert services.safe_harvest_date(plantings[0]) is None


# --- check_harvest_allowed: граничні випадки ------------------------------


def test_no_treatments_allowed(plantings):
    result = services.check_harvest_allowed(plantings[0], JUNE_1)
    assert result == services.HarvestCheck(allowed=True, safe_date=None, blocking_treatment=None)


def test_allowed_exactly_on_safe_date(plantings, fungicide, make_treatment):
    make_treatment(plantings[0], fungicide, JUNE_1)
    result = services.check_harvest_allowed(plantings[0], date(2026, 6, 15))
    assert result.allowed is True
    assert result.safe_date == date(2026, 6, 15)
    assert result.blocking_treatment is None


def test_blocked_one_day_before_safe_date(plantings, fungicide, make_treatment):
    treatment = make_treatment(plantings[0], fungicide, JUNE_1)
    result = services.check_harvest_allowed(plantings[0], date(2026, 6, 14))
    assert result.allowed is False
    assert result.safe_date == date(2026, 6, 15)
    assert result.blocking_treatment == treatment


def test_blocked_on_treatment_day(plantings, fungicide, make_treatment):
    make_treatment(plantings[0], fungicide, JUNE_1)
    assert services.check_harvest_allowed(plantings[0], JUNE_1).allowed is False


def test_zero_waiting_period_allows_same_day(plantings, fertilizer, make_treatment):
    make_treatment(plantings[0], fertilizer, JUNE_1)
    result = services.check_harvest_allowed(plantings[0], JUNE_1)
    assert result.allowed is True
    assert result.safe_date == JUNE_1


def test_several_products_longest_blocks(plantings, fungicide, insecticide, make_treatment):
    blocking = make_treatment(plantings[0], insecticide, JUNE_1)  # до 01.07
    make_treatment(plantings[0], fungicide, date(2026, 6, 10))  # до 24.06
    result = services.check_harvest_allowed(plantings[0], date(2026, 6, 25))
    assert result.allowed is False
    assert result.safe_date == date(2026, 7, 1)
    assert result.blocking_treatment == blocking
    assert services.check_harvest_allowed(plantings[0], date(2026, 7, 1)).allowed is True


def test_several_products_later_short_one_blocks(plantings, fungicide, fertilizer, make_treatment):
    blocking = make_treatment(plantings[0], fungicide, JUNE_1)  # до 15.06
    make_treatment(plantings[0], fertilizer, date(2026, 6, 10))  # одразу
    result = services.check_harvest_allowed(plantings[0], date(2026, 6, 12))
    assert result.allowed is False
    assert result.blocking_treatment == blocking


def test_treatment_after_harvest_date_is_ignored(plantings, fungicide, make_treatment):
    make_treatment(plantings[0], fungicide, date(2026, 6, 20))
    result = services.check_harvest_allowed(plantings[0], date(2026, 6, 19))
    assert result == services.HarvestCheck(allowed=True, safe_date=None, blocking_treatment=None)
    # Але safe_harvest_date враховує всі обробки.
    assert services.safe_harvest_date(plantings[0]) == date(2026, 7, 4)


def test_treatment_after_harvest_ignored_earlier_one_counts(
    plantings, fungicide, insecticide, make_treatment
):
    make_treatment(plantings[0], fungicide, JUNE_1)  # до 15.06
    make_treatment(plantings[0], insecticide, date(2026, 6, 20))  # після збору
    result = services.check_harvest_allowed(plantings[0], date(2026, 6, 16))
    assert result.allowed is True
    assert result.safe_date == date(2026, 6, 15)


def test_tie_on_safe_date_picks_later_treatment(plantings, fungicide, insecticide, make_treatment):
    make_treatment(plantings[0], insecticide, JUNE_1)  # 01.06 + 30 = 01.07
    later = make_treatment(plantings[0], fungicide, date(2026, 6, 17))  # 17.06 + 14 = 01.07
    result = services.check_harvest_allowed(plantings[0], date(2026, 6, 20))
    assert result.safe_date == date(2026, 7, 1)
    assert result.blocking_treatment == later


# --- Статус для списку насаджень ------------------------------------------


def test_harvest_status_by_planting(plantings, fungicide, make_treatment):
    make_treatment(plantings[0], fungicide, JUNE_1)
    make_treatment(plantings[1], fungicide, date(2026, 5, 1))
    statuses = services.harvest_status_by_planting(plantings, on_date=date(2026, 6, 5))
    assert statuses[plantings[0].pk].allowed is False
    assert statuses[plantings[0].pk].safe_date == date(2026, 6, 15)
    assert statuses[plantings[1].pk].allowed is True
    assert statuses[plantings[2].pk].safe_date is None


def test_harvest_status_matches_check(plantings, fungicide, insecticide, make_treatment):
    make_treatment(plantings[0], insecticide, JUNE_1)
    make_treatment(plantings[0], fungicide, date(2026, 6, 10))
    make_treatment(plantings[0], fungicide, date(2026, 6, 30))
    for day in (date(2026, 6, 5), date(2026, 6, 29), date(2026, 7, 1)):
        statuses = services.harvest_status_by_planting(plantings, on_date=day)
        assert statuses[plantings[0].pk] == services.check_harvest_allowed(plantings[0], day)


def test_harvest_status_uses_constant_number_of_queries(
    plantings, fungicide, make_treatment, django_assert_num_queries
):
    for planting in plantings:
        make_treatment(planting, fungicide, JUNE_1)
    with django_assert_num_queries(1):
        services.attach_harvest_status(plantings, on_date=JUNE_1)


def test_attach_harvest_status(plantings, fungicide, make_treatment):
    make_treatment(plantings[2], fungicide, JUNE_1)
    result = services.attach_harvest_status(Planting.objects.all(), on_date=JUNE_1)
    by_pk = {p.pk: p.harvest_check.allowed for p in result}
    assert by_pk == {plantings[0].pk: True, plantings[1].pk: True, plantings[2].pk: False}


# --- Фільтр журналу -------------------------------------------------------


@pytest.fixture
def journal(plantings, fungicide, insecticide, make_treatment):
    """plantings[0], [1] на ділянці plot, plantings[2] на plot2."""
    return [
        make_treatment(plantings[0], fungicide, date(2026, 5, 1)),
        make_treatment(plantings[1], insecticide, date(2026, 5, 15)),
        make_treatment(plantings[2], fungicide, date(2026, 6, 1)),
    ]


def pks(qs):
    return {t.pk for t in qs}


def test_filter_without_params(journal):
    assert pks(services.filter_treatments()) == pks(journal)


def test_filter_by_plot(journal, plot, plot2):
    assert pks(services.filter_treatments(plot=plot)) == {journal[0].pk, journal[1].pk}
    assert pks(services.filter_treatments(plot=plot2.pk)) == {journal[2].pk}


def test_filter_by_product(journal, fungicide):
    assert pks(services.filter_treatments(product=fungicide)) == {journal[0].pk, journal[2].pk}


def test_filter_by_date_range_inclusive(journal):
    result = services.filter_treatments(date_from=date(2026, 5, 1), date_to=date(2026, 5, 15))
    assert pks(result) == {journal[0].pk, journal[1].pk}
    assert pks(services.filter_treatments(date_from=date(2026, 5, 16))) == {journal[2].pk}
    assert pks(services.filter_treatments(date_to=date(2026, 4, 30))) == set()


def test_filter_combined(journal, plot, fungicide):
    result = services.filter_treatments(plot=plot, product=fungicide, date_to=date(2026, 5, 31))
    assert pks(result) == {journal[0].pk}


def test_journal_ordered_newest_first(journal):
    assert list(services.filter_treatments()) == [journal[2], journal[1], journal[0]]


# --- Видалення з повідомленням --------------------------------------------


def test_delete_product_in_use_returns_message(journal, fungicide):
    deleted, error = delete_object(fungicide)
    assert deleted is False
    assert "Неможливо видалити «Хорус»" in error and "обробки: 2" in error
    assert Product.objects.filter(pk=fungicide.pk).exists()


def test_delete_planting_with_treatments_returns_message(journal, plantings):
    deleted, error = delete_object(plantings[0])
    assert deleted is False
    assert "обробки: 1" in error


# --- Демо-дані ------------------------------------------------------------


DEMO_TODAY = date(2026, 11, 27)


@pytest.fixture
def demo(agronomist):
    create_demo_orchard()
    return services.create_demo_treatments(author=agronomist, today=DEMO_TODAY)


def test_create_demo_treatments(demo):
    assert demo["products"] == 7
    assert demo["treatments"] == Treatment.objects.count() > 0
    periods = set(Product.objects.values_list("waiting_period_days", flat=True))
    assert len(periods) >= 5 and 0 in periods


def test_demo_seasonal_treatments_in_spring_or_before_harvest(demo):
    for treatment in Treatment.objects.filter(notes=services.DEMO_NOTE):
        assert treatment.date.year in (DEMO_TODAY.year, DEMO_TODAY.year - 1)
        assert 4 <= treatment.date.month <= 9


def test_demo_autumn_treatments_recent_and_blocking(demo):
    autumn = Treatment.objects.filter(notes=services.DEMO_AUTUMN_NOTE).select_related("product")
    assert autumn
    for treatment in autumn:
        assert 2 <= (DEMO_TODAY - treatment.date).days <= 20
        assert treatment.product.waiting_period_days > (DEMO_TODAY - treatment.date).days


def test_demo_has_blocked_and_allowed_plantings(demo):
    statuses = services.harvest_status_by_planting(Planting.objects.all(), on_date=DEMO_TODAY)
    allowed = [s.allowed for s in statuses.values()]
    assert allowed.count(False) >= 3
    assert allowed.count(True) >= 3


def test_demo_treatments_valid(demo):
    for treatment in Treatment.objects.all():
        treatment.full_clean()


def test_demo_treatments_idempotent_and_shift_autumn_dates(demo, agronomist):
    count = Treatment.objects.count()
    later = DEMO_TODAY + timedelta(days=3)
    created = services.create_demo_treatments(author=agronomist, today=later)
    assert created == {"products": 0, "treatments": 0}
    assert Treatment.objects.count() == count
    autumn_dates = Treatment.objects.filter(notes=services.DEMO_AUTUMN_NOTE).values_list("date", flat=True)
    assert max(autumn_dates) == later - timedelta(days=min(t[1] for t in services.DEMO_AUTUMN_TREATMENTS))


def test_demo_treatments_skip_future_dates(agronomist):
    create_demo_orchard()
    today = date(2026, 5, 1)
    services.create_demo_treatments(author=agronomist, today=today)
    assert not Treatment.objects.filter(date__gt=today).exists()
    seasonal = Treatment.objects.filter(notes=services.DEMO_NOTE)
    assert seasonal.filter(date__year=2026).exists()
    assert seasonal.filter(date__year=2026).count() < sum(1 for t in services.DEMO_TREATMENTS if t[1] == 0)
