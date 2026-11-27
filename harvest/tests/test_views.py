from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from harvest.models import Harvest, Worker

LIST_URLS = ["harvest:harvest_list", "harvest:worker_list", "harvest:payouts"]
FORM_URLS = ["harvest:harvest_create", "harvest:worker_create"]


def harvest_post(planting, worker, on, **kwargs):
    data = {
        "date": on.isoformat(),
        "planting": planting.pk,
        "worker": worker.pk,
        "weight_kg": "120.50",
        "rate_per_kg": "8.00",
        "notes": "",
    }
    data.update(kwargs)
    return data


@pytest.fixture
def today():
    return timezone.localdate()


@pytest.fixture
def treated(plantings, fungicide, make_treatment, today):
    """Насадження 0: обробка фунгіцидом (14 днів) 20 днів тому, збір дозволений з сьогодні − 6."""
    return make_treatment(plantings[0], fungicide, today - timedelta(days=20))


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


@pytest.mark.parametrize("url_name", LIST_URLS + FORM_URLS)
def test_user_without_role_gets_403(client, django_user_model, url_name):
    user = django_user_model.objects.create_user("x@test.com", "x", full_name="X", role="")
    client.force_login(user)
    assert client.get(reverse(url_name)).status_code == 403


def test_user_without_role_cannot_post_harvest(client, django_user_model, plantings, worker, today):
    user = django_user_model.objects.create_user("x@test.com", "x", full_name="X", role="")
    client.force_login(user)
    response = client.post(reverse("harvest:harvest_create"), harvest_post(plantings[0], worker, today))
    assert response.status_code == 403
    assert not Harvest.objects.exists()


# --- Журнал і фільтри -----------------------------------------------------


def test_journal_shows_columns_and_totals(client, owner, journal):
    client.force_login(owner)
    response = client.get(reverse("harvest:harvest_list"))
    html = response.content.decode()
    for text in ("01.05.2026", "Північна", "Регіна", "Коваль Оксана", "100,50", "6,25", "1250,00"):
        assert text in html
    assert "360,83" in html and "2526,31" in html
    assert response.context["totals"]["weight_kg"] == Decimal("360.83")


def test_journal_filter_full_page(client, owner, journal, worker2):
    client.force_login(owner)
    response = client.get(reverse("harvest:harvest_list"), {"worker": worker2.pk})
    assert "<html" in response.content.decode()
    assert list(response.context["harvests"]) == [journal[1]]


def test_journal_htmx_returns_only_table(client, owner, journal, plantings):
    client.force_login(owner)
    response = client.get(
        reverse("harvest:harvest_list"),
        {"planting": plantings[0].pk, "worker": "", "date_from": "2026-05-02", "date_to": ""},
        HTTP_HX_REQUEST="true",
    )
    html = response.content.decode()
    assert "<html" not in html
    assert 'id="harvest-table"' in html
    assert list(response.context["harvests"]) == [journal[1]]
    assert "400,00" in html  # підсумок відфільтрованих


def test_journal_invalid_filter_shows_all(client, owner, journal):
    client.force_login(owner)
    response = client.get(reverse("harvest:harvest_list"), {"date_from": "abc"})
    assert response.status_code == 200
    assert len(response.context["harvests"]) == 4


# --- Додавання, редагування, видалення збору ------------------------------


def test_create_harvest_allowed(client, agronomist, treated, plantings, worker, today):
    client.force_login(agronomist)
    response = client.post(
        reverse("harvest:harvest_create"),
        harvest_post(plantings[0], worker, today - timedelta(days=6)),
    )
    assert response.status_code == 302
    harvest = Harvest.objects.get()
    assert harvest.created_by == agronomist


def test_create_harvest_blocked_shows_message(client, owner, treated, plantings, worker, today):
    client.force_login(owner)
    response = client.post(
        reverse("harvest:harvest_create"),
        harvest_post(plantings[0], worker, today - timedelta(days=7)),
    )
    assert response.status_code == 200
    assert not Harvest.objects.exists()
    html = response.content.decode()
    assert "заборонено" in html
    assert "Хорус" in html
    assert f"{today - timedelta(days=6):%d.%m.%Y}" in html


def test_create_ignores_created_by_from_post(client, agronomist, owner, plantings, worker, today):
    client.force_login(agronomist)
    data = harvest_post(plantings[0], worker, today, created_by=owner.pk)
    client.post(reverse("harvest:harvest_create"), data)
    assert Harvest.objects.get().created_by == agronomist


def test_create_form_hides_inactive_workers(client, owner, worker):
    Worker.objects.create(full_name="Звільнений", is_active=False)
    client.force_login(owner)
    response = client.get(reverse("harvest:harvest_create"))
    assert list(response.context["form"].fields["worker"].queryset) == [worker]


def test_edit_harvest_with_violation_is_blocked(
    client, agronomist, treated, plantings, worker, make_harvest, today
):
    harvest = make_harvest(plantings[0], worker, today)
    client.force_login(agronomist)
    response = client.post(
        reverse("harvest:harvest_update", args=[harvest.pk]),
        harvest_post(plantings[0], worker, today - timedelta(days=10)),
    )
    assert response.status_code == 200
    assert "Збір дозволений з" in response.content.decode()
    harvest.refresh_from_db()
    assert harvest.date == today


def test_edit_harvest_allowed(client, owner, agronomist, plantings, worker, make_harvest, today):
    harvest = make_harvest(plantings[0], worker, today)
    client.force_login(owner)
    response = client.post(
        reverse("harvest:harvest_update", args=[harvest.pk]),
        harvest_post(plantings[1], worker, today, weight_kg="77"),
    )
    assert response.status_code == 302
    harvest.refresh_from_db()
    assert harvest.planting == plantings[1]
    assert harvest.weight_kg == 77
    assert harvest.created_by == agronomist


def test_edit_keeps_inactive_current_worker(client, owner, plantings, make_harvest, today):
    inactive = Worker.objects.create(full_name="Звільнений", is_active=False)
    harvest = make_harvest(plantings[0], inactive, today)
    client.force_login(owner)
    response = client.get(reverse("harvest:harvest_update", args=[harvest.pk]))
    assert inactive in response.context["form"].fields["worker"].queryset


def test_delete_harvest(client, owner, journal):
    client.force_login(owner)
    response = client.post(reverse("harvest:harvest_delete", args=[journal[0].pk]))
    assert response.status_code == 302
    assert Harvest.objects.count() == 3


# --- Працівники -----------------------------------------------------------


def test_worker_create_and_update(client, agronomist):
    client.force_login(agronomist)
    client.post(
        reverse("harvest:worker_create"),
        {"full_name": "Шевчук Андрій", "phone": "", "is_active": "on"},
    )
    worker = Worker.objects.get()
    assert worker.is_active
    client.post(
        reverse("harvest:worker_update", args=[worker.pk]),
        {"full_name": "Шевчук Андрій", "phone": "+380"},
    )
    worker.refresh_from_db()
    assert worker.phone == "+380" and not worker.is_active


def test_worker_list(client, owner, worker):
    client.force_login(owner)
    html = client.get(reverse("harvest:worker_list")).content.decode()
    assert "Коваль Оксана" in html and "+380501112233" in html


def test_delete_worker_with_harvests_shows_message(client, owner, journal, worker):
    client.force_login(owner)
    response = client.post(reverse("harvest:worker_delete", args=[worker.pk]), follow=True)
    assert response.status_code == 200
    assert "Неможливо видалити" in response.content.decode()
    assert Worker.objects.filter(pk=worker.pk).exists()


def test_delete_worker_without_harvests(client, owner, worker):
    client.force_login(owner)
    client.post(reverse("harvest:worker_delete", args=[worker.pk]))
    assert not Worker.objects.exists()


# --- Виплати --------------------------------------------------------------


def test_payouts_page(client, owner, journal):
    client.force_login(owner)
    response = client.get(
        reverse("harvest:payouts"), {"date_from": "2026-05-01", "date_to": "2026-05-31"}
    )
    html = response.content.decode()
    assert [r.worker.full_name for r in response.context["rows"]] == ["Бондар Марія", "Коваль Оксана"]
    assert response.context["total"]["harvest_count"] == 3
    assert "2454,00" in html  # 804 + 400 + 1250


def test_payouts_default_period_is_current_month(client, owner, plantings, worker, make_harvest, today):
    make_harvest(plantings[0], worker, today)
    client.force_login(owner)
    response = client.get(reverse("harvest:payouts"))
    assert response.context["form"].cleaned_data["date_from"] == today.replace(day=1)
    assert response.context["total"]["harvest_count"] == 1


def test_payouts_invalid_period(client, owner, journal):
    client.force_login(owner)
    response = client.get(
        reverse("harvest:payouts"), {"date_from": "2026-06-01", "date_to": "2026-05-01"}
    )
    assert "rows" not in response.context
    assert "не може бути пізнішою" in response.content.decode()
