from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from treatments.models import Product, Treatment

LIST_URLS = ["treatments:treatment_list", "treatments:product_list"]
FORM_URLS = ["treatments:treatment_create", "treatments:product_create"]


# --- Доступ ---------------------------------------------------------------


@pytest.mark.parametrize("url_name", LIST_URLS + FORM_URLS)
def test_pages_require_login(client, db, url_name):
    response = client.get(reverse(url_name))
    assert response.status_code == 302
    assert reverse("login") in response.url


@pytest.mark.parametrize("url_name", LIST_URLS + FORM_URLS)
@pytest.mark.parametrize("role_user", ["owner", "agronomist"])
def test_pages_open_for_both_roles(client, request, url_name, role_user):
    client.force_login(request.getfixturevalue(role_user))
    assert client.get(reverse(url_name)).status_code == 200


def test_user_without_role_gets_403(client, django_user_model):
    user = django_user_model.objects.create_user("x@test.com", "x", full_name="X", role="")
    client.force_login(user)
    assert client.get(reverse("treatments:treatment_list")).status_code == 403


# --- Журнал і фільтри -----------------------------------------------------


@pytest.fixture
def journal(plantings, fungicide, insecticide, make_treatment):
    return [
        make_treatment(plantings[0], fungicide, date(2026, 5, 1), dose="640.5"),
        make_treatment(plantings[1], insecticide, date(2026, 5, 15)),
        make_treatment(plantings[2], fungicide, date(2026, 6, 1)),
    ]


def test_journal_shows_columns(client, owner, journal):
    client.force_login(owner)
    html = client.get(reverse("treatments:treatment_list")).content.decode()
    for text in ("01.05.2026", "Північна", "Регіна", "Хорус", "640,5 г", "Агроном"):
        assert text in html


def test_journal_filter_full_page(client, owner, journal, plot2):
    client.force_login(owner)
    response = client.get(reverse("treatments:treatment_list"), {"plot": plot2.pk})
    assert "<html" in response.content.decode()
    assert list(response.context["treatments"]) == [journal[2]]


def test_journal_htmx_returns_only_table(client, owner, journal, fungicide):
    client.force_login(owner)
    response = client.get(
        reverse("treatments:treatment_list"),
        {"product": fungicide.pk, "date_from": "2026-05-02", "date_to": "", "plot": ""},
        HTTP_HX_REQUEST="true",
    )
    html = response.content.decode()
    assert "<html" not in html
    assert 'id="treatment-table"' in html
    assert list(response.context["treatments"]) == [journal[2]]


def test_journal_invalid_filter_shows_all(client, owner, journal):
    client.force_login(owner)
    response = client.get(reverse("treatments:treatment_list"), {"date_from": "abc"})
    assert response.status_code == 200
    assert len(response.context["treatments"]) == 3


# --- Додавання, редагування, видалення обробки ----------------------------


def test_create_treatment_sets_created_by(client, agronomist, plantings, fungicide):
    client.force_login(agronomist)
    response = client.post(
        reverse("treatments:treatment_create"),
        {
            "date": timezone.localdate().isoformat(),
            "planting": plantings[0].pk,
            "product": fungicide.pk,
            "dose": "1.25",
        },
    )
    assert response.status_code == 302
    treatment = Treatment.objects.get()
    assert treatment.created_by == agronomist


def test_create_treatment_ignores_posted_created_by(client, agronomist, owner, plantings, fungicide):
    client.force_login(agronomist)
    client.post(
        reverse("treatments:treatment_create"),
        {
            "date": "2026-06-01",
            "planting": plantings[0].pk,
            "product": fungicide.pk,
            "dose": "1",
            "created_by": owner.pk,
        },
    )
    assert Treatment.objects.get().created_by == agronomist


def test_create_treatment_future_date_and_zero_dose_errors(client, owner, plantings, fungicide):
    client.force_login(owner)
    response = client.post(
        reverse("treatments:treatment_create"),
        {
            "date": (timezone.localdate() + timedelta(days=1)).isoformat(),
            "planting": plantings[0].pk,
            "product": fungicide.pk,
            "dose": "0",
        },
    )
    assert response.status_code == 200
    assert set(response.context["form"].errors) == {"date", "dose"}
    assert "Дата не може бути в майбутньому." in response.content.decode()
    assert not Treatment.objects.exists()


def test_update_treatment_keeps_author(client, owner, agronomist, journal):
    client.force_login(owner)
    treatment = journal[0]
    response = client.post(
        reverse("treatments:treatment_update", args=[treatment.pk]),
        {
            "date": "2026-05-02",
            "planting": treatment.planting_id,
            "product": treatment.product_id,
            "dose": "2",
        },
    )
    assert response.status_code == 302
    treatment.refresh_from_db()
    assert treatment.date == date(2026, 5, 2)
    assert treatment.created_by == agronomist


def test_delete_treatment(client, owner, journal):
    client.force_login(owner)
    response = client.post(reverse("treatments:treatment_delete", args=[journal[0].pk]))
    assert response.status_code == 302
    assert Treatment.objects.count() == 2


# --- Препарати ------------------------------------------------------------


def test_create_product(client, agronomist):
    client.force_login(agronomist)
    response = client.post(
        reverse("treatments:product_create"),
        {"name": "Скор", "kind": "fungicide", "unit": "ml", "waiting_period_days": 21},
    )
    assert response.status_code == 302
    assert Product.objects.get(name="Скор").waiting_period_days == 21


def test_create_product_negative_period_error(client, owner):
    client.force_login(owner)
    response = client.post(
        reverse("treatments:product_create"),
        {"name": "Скор", "kind": "fungicide", "unit": "ml", "waiting_period_days": -1},
    )
    assert response.status_code == 200
    assert "waiting_period_days" in response.context["form"].errors


def test_update_product(client, owner, fungicide):
    client.force_login(owner)
    client.post(
        reverse("treatments:product_update", args=[fungicide.pk]),
        {"name": "Хорус", "kind": "fungicide", "unit": "g", "waiting_period_days": 28},
    )
    fungicide.refresh_from_db()
    assert fungicide.waiting_period_days == 28


def test_delete_unused_product(client, owner, fertilizer):
    client.force_login(owner)
    response = client.post(reverse("treatments:product_delete", args=[fertilizer.pk]))
    assert response.status_code == 302
    assert not Product.objects.filter(pk=fertilizer.pk).exists()


def test_delete_product_in_use_shows_message(client, owner, journal, fungicide):
    client.force_login(owner)
    response = client.post(
        reverse("treatments:product_delete", args=[fungicide.pk]), follow=True
    )
    assert response.status_code == 200
    assert "Неможливо видалити «Хорус»" in response.content.decode()
    assert Product.objects.filter(pk=fungicide.pk).exists()


def test_delete_planting_with_treatments_shows_message(client, owner, journal, plantings):
    client.force_login(owner)
    response = client.post(
        reverse("orchard:planting_delete", args=[plantings[0].pk]), follow=True
    )
    assert "Неможливо видалити" in response.content.decode()


# --- Статус збору в списку насаджень --------------------------------------


def test_planting_list_shows_harvest_status(client, agronomist, plantings, fungicide, make_treatment):
    today = timezone.localdate()
    make_treatment(plantings[0], fungicide, today - timedelta(days=4))
    client.force_login(agronomist)
    response = client.get(reverse("orchard:planting_list"))
    html = response.content.decode()
    safe = (today + timedelta(days=10)).strftime("%d.%m.%Y")
    assert f"Заборонено до {safe}" in html
    assert "Хорус" in html and "очікування 14 дн." in html
    assert html.count("Дозволено") == 2


def test_planting_list_htmx_keeps_status(client, owner, plantings, fungicide, make_treatment, plot2):
    make_treatment(plantings[2], fungicide, timezone.localdate())
    client.force_login(owner)
    response = client.get(
        reverse("orchard:planting_list"), {"plot": plot2.pk}, HTTP_HX_REQUEST="true"
    )
    assert "Заборонено до" in response.content.decode()
    assert response.context["total_trees"] == 30


def test_plot_detail_shows_harvest_status(client, owner, plantings, plot):
    client.force_login(owner)
    html = client.get(reverse("orchard:plot_detail", args=[plot.pk])).content.decode()
    assert html.count("Дозволено") == 2
