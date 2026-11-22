import pytest
from django.urls import reverse

from accounts.models import Role, User
from orchard.models import Culture, Planting, Variety


@pytest.fixture
def owner(db):
    return User.objects.create_user("owner@test.com", "x", full_name="Власник", role=Role.OWNER)


@pytest.fixture
def agronomist(db):
    return User.objects.create_user("agro@test.com", "x", full_name="Агроном", role=Role.AGRONOMIST)


LIST_URLS = ["orchard:planting_list", "orchard:variety_list", "orchard:plot_list"]


@pytest.mark.parametrize("url_name", LIST_URLS)
def test_lists_require_login(client, db, url_name):
    response = client.get(reverse(url_name))
    assert response.status_code == 302
    assert reverse("login") in response.url


@pytest.mark.parametrize("url_name", LIST_URLS)
@pytest.mark.parametrize("role_user", ["owner", "agronomist"])
def test_lists_open_for_both_roles(client, request, url_name, role_user):
    client.force_login(request.getfixturevalue(role_user))
    assert client.get(reverse(url_name)).status_code == 200


def test_planting_list_filter_full_page(client, owner, plantings):
    client.force_login(owner)
    response = client.get(reverse("orchard:planting_list"), {"culture": Culture.APPLE})
    html = response.content.decode()
    assert "<html" in html
    assert "Голден Делішес" in html
    assert response.context["total_trees"] == 50


def test_planting_list_htmx_returns_only_table(client, owner, plantings, plot2):
    client.force_login(owner)
    response = client.get(
        reverse("orchard:planting_list"), {"plot": plot2.pk}, HTTP_HX_REQUEST="true"
    )
    html = response.content.decode()
    assert "<html" not in html
    assert 'id="planting-table"' in html
    assert list(response.context["plantings"]) == [plantings[2]]
    assert response.context["total_trees"] == 30


def test_plot_detail_shows_plantings_and_total(client, agronomist, plantings, plot):
    client.force_login(agronomist)
    response = client.get(reverse("orchard:plot_detail", args=[plot.pk]))
    assert response.status_code == 200
    assert response.context["total_trees"] == 150
    assert len(response.context["plantings"]) == 2


def test_create_planting(client, agronomist, plot, cherry):
    client.force_login(agronomist)
    response = client.post(
        reverse("orchard:planting_create"),
        {"plot": plot.pk, "variety": cherry.pk, "planting_year": 2020, "tree_count": 40},
    )
    assert response.status_code == 302
    assert Planting.objects.filter(plot=plot, variety=cherry, tree_count=40).exists()


def test_create_duplicate_planting_shows_form_error(client, owner, plantings, plot, cherry):
    client.force_login(owner)
    response = client.post(
        reverse("orchard:planting_create"),
        {"plot": plot.pk, "variety": cherry.pk, "planting_year": 2015, "tree_count": 5},
    )
    assert response.status_code == 200
    assert "вже є насадження цього сорту" in response.content.decode()


def test_delete_protected_variety_shows_message(client, owner, plantings, cherry):
    client.force_login(owner)
    response = client.post(reverse("orchard:variety_delete", args=[cherry.pk]), follow=True)
    assert response.status_code == 200
    assert "Неможливо видалити «Регіна»" in response.content.decode()
    assert Variety.objects.filter(pk=cherry.pk).exists()


def test_delete_protected_plot_shows_message(client, owner, plantings, plot):
    client.force_login(owner)
    response = client.post(reverse("orchard:plot_delete", args=[plot.pk]), follow=True)
    assert response.status_code == 200
    assert "Неможливо видалити" in response.content.decode()


def test_delete_unused_variety(client, owner, apple):
    client.force_login(owner)
    response = client.post(reverse("orchard:variety_delete", args=[apple.pk]))
    assert response.status_code == 302
    assert not Variety.objects.filter(pk=apple.pk).exists()
