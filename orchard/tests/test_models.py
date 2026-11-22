from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from orchard.models import Culture, Planting, Plot, Variety, current_year


def make_planting(plot, variety, **kwargs):
    data = {"plot": plot, "variety": variety, "planting_year": 2015, "tree_count": 10}
    data.update(kwargs)
    return Planting(**data)


# --- Унікальність ---------------------------------------------------------


def test_variety_name_unique(cherry):
    with pytest.raises(IntegrityError):
        Variety.objects.create(name="Регіна", culture=Culture.CHERRY, ripening_period="червень")


def test_plot_name_unique(plot):
    with pytest.raises(IntegrityError):
        Plot.objects.create(name="Північна", area_ha=Decimal("1"))


def test_planting_unique_plot_variety_year_db(plot, cherry):
    make_planting(plot, cherry).save()
    with pytest.raises(IntegrityError):
        make_planting(plot, cherry).save()


def test_planting_unique_plot_variety_year_validation(plot, cherry):
    make_planting(plot, cherry).save()
    with pytest.raises(ValidationError) as exc:
        make_planting(plot, cherry).full_clean()
    assert "вже є насадження цього сорту" in str(exc.value)


def test_planting_same_variety_other_year_or_plot_allowed(plot, plot2, cherry):
    make_planting(plot, cherry).save()
    make_planting(plot, cherry, planting_year=2016).full_clean()
    make_planting(plot2, cherry).full_clean()


# --- Кількість дерев, рік, площа ------------------------------------------


@pytest.mark.parametrize("count", [0, -5])
def test_tree_count_at_least_one_validation(plot, cherry, count):
    with pytest.raises(ValidationError) as exc:
        make_planting(plot, cherry, tree_count=count).full_clean()
    assert "tree_count" in exc.value.message_dict


def test_tree_count_zero_rejected_by_db(plot, cherry):
    with pytest.raises(IntegrityError), transaction.atomic():
        make_planting(plot, cherry, tree_count=0).save()


def test_tree_count_one_is_valid(plot, cherry):
    make_planting(plot, cherry, tree_count=1).full_clean()


@pytest.mark.parametrize("year", [1949, current_year() + 1])
def test_planting_year_out_of_range(plot, cherry, year):
    with pytest.raises(ValidationError) as exc:
        make_planting(plot, cherry, planting_year=year).full_clean()
    assert "planting_year" in exc.value.message_dict


@pytest.mark.parametrize("year", [1950, current_year()])
def test_planting_year_bounds_are_valid(plot, cherry, year):
    make_planting(plot, cherry, planting_year=year).full_clean()


@pytest.mark.parametrize("area", [Decimal("0"), Decimal("-1")])
def test_plot_area_must_be_positive(db, area):
    with pytest.raises(ValidationError) as exc:
        Plot(name="Нова", area_ha=area).full_clean()
    assert "area_ha" in exc.value.message_dict


def test_plot_area_zero_rejected_by_db(db):
    with pytest.raises(IntegrityError), transaction.atomic():
        Plot.objects.create(name="Нова", area_ha=Decimal("0"))


# --- Вік ------------------------------------------------------------------


def test_age(plot, cherry):
    assert make_planting(plot, cherry, planting_year=current_year() - 7).age == 7
    assert make_planting(plot, cherry, planting_year=current_year()).age == 0


# --- Захист від видалення -------------------------------------------------


def test_variety_in_use_cannot_be_deleted(plot, cherry):
    make_planting(plot, cherry).save()
    with pytest.raises(ProtectedError):
        cherry.delete()


def test_plot_in_use_cannot_be_deleted(plot, cherry):
    make_planting(plot, cherry).save()
    with pytest.raises(ProtectedError):
        plot.delete()
