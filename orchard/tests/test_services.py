from orchard import services
from orchard.models import Culture, Planting, Plot, Variety


# --- Фільтрація і підсумки ------------------------------------------------


def test_filter_without_params_returns_all(plantings):
    assert services.filter_plantings().count() == 3
    assert services.filter_plantings(culture="", plot=None).count() == 3


def test_filter_by_culture(plantings):
    result = services.filter_plantings(culture=Culture.CHERRY)
    assert {p.pk for p in result} == {plantings[0].pk, plantings[2].pk}


def test_filter_by_plot(plantings, plot):
    result = services.filter_plantings(plot=plot)
    assert {p.pk for p in result} == {plantings[0].pk, plantings[1].pk}


def test_filter_by_plot_id(plantings, plot2):
    assert [p.pk for p in services.filter_plantings(plot=plot2.pk)] == [plantings[2].pk]


def test_filter_by_culture_and_plot(plantings, plot):
    result = services.filter_plantings(culture=Culture.APPLE, plot=plot)
    assert [p.pk for p in result] == [plantings[1].pk]


def test_filter_no_matches(plantings):
    assert services.filter_plantings(culture=Culture.PEACH).count() == 0


def test_total_trees(plantings, plot):
    assert services.total_trees(services.filter_plantings()) == 180
    assert services.total_trees(services.filter_plantings(culture=Culture.CHERRY)) == 130
    assert services.total_trees(services.plot_plantings(plot)) == 150


def test_total_trees_empty_is_zero(db):
    assert services.total_trees(Planting.objects.none()) == 0
    assert services.total_trees(Planting.objects.all()) == 0


def test_plot_plantings_only_this_plot(plantings, plot2):
    assert list(services.plot_plantings(plot2)) == [plantings[2]]


# --- Видалення ------------------------------------------------------------


def test_delete_object_unused(cherry):
    deleted, error = services.delete_object(cherry)
    assert deleted is True and error is None
    assert not Variety.objects.filter(name="Регіна").exists()


def test_delete_object_protected_returns_message(plantings, cherry, plot):
    deleted, error = services.delete_object(cherry)
    assert deleted is False
    assert "Регіна" in error and "використовується" in error and "2" in error
    assert Variety.objects.filter(pk=cherry.pk).exists()

    deleted, error = services.delete_object(plot)
    assert deleted is False
    assert Plot.objects.filter(pk=plot.pk).exists()


def test_delete_planting(plantings):
    deleted, _ = services.delete_object(plantings[0])
    assert deleted
    assert Planting.objects.count() == 2


# --- Демо-дані ------------------------------------------------------------


def test_create_demo_orchard(db):
    created = services.create_demo_orchard()
    assert created == {"plots": 3, "varieties": 10, "plantings": 10}
    for culture in (Culture.CHERRY, Culture.APRICOT, Culture.PEACH, Culture.APPLE):
        assert 2 <= Variety.objects.filter(culture=culture).count() <= 3


def test_create_demo_orchard_is_idempotent(db):
    services.create_demo_orchard()
    created = services.create_demo_orchard()
    assert created == {"plots": 0, "varieties": 0, "plantings": 0}
    assert Planting.objects.count() == 10


def test_demo_plantings_are_valid(db):
    services.create_demo_orchard()
    for planting in Planting.objects.all():
        planting.full_clean()
