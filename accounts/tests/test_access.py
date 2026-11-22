import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.http import HttpResponse
from django.test import RequestFactory
from django.urls import reverse
from django.views import View

from accounts.mixins import RoleRequiredMixin
from accounts.models import Role, User

PASSWORD = "demo12345"


@pytest.fixture
def owner(db):
    return User.objects.create_user("owner@test.com", PASSWORD, full_name="Власник", role=Role.OWNER)


@pytest.fixture
def agronomist(db):
    return User.objects.create_user(
        "agro@test.com", PASSWORD, full_name="Агроном", role=Role.AGRONOMIST
    )


# --- Вхід / вихід ---------------------------------------------------------


def test_login_page_opens(client, db):
    response = client.get(reverse("login"))
    assert response.status_code == 200
    assert "Увійти" in response.content.decode()


def test_login_with_email_redirects_to_dashboard(client, owner):
    response = client.post(reverse("login"), {"username": "owner@test.com", "password": PASSWORD})
    assert response.status_code == 302
    assert response.url == reverse("dashboard")
    assert client.get(reverse("dashboard")).status_code == 200


def test_login_with_wrong_password_fails(client, owner):
    response = client.post(reverse("login"), {"username": "owner@test.com", "password": "wrong"})
    assert response.status_code == 200
    assert "_auth_user_id" not in client.session


def test_inactive_user_cannot_login(client, owner):
    owner.is_active = False
    owner.save()
    client.post(reverse("login"), {"username": "owner@test.com", "password": PASSWORD})
    assert "_auth_user_id" not in client.session


def test_logout(client, owner):
    client.force_login(owner)
    response = client.post(reverse("logout"))
    assert response.status_code == 302
    assert response.url == reverse("login")
    assert "_auth_user_id" not in client.session


def test_no_registration_page(client, db):
    assert client.get("/register/").status_code == 404
    assert client.get("/signup/").status_code == 404


# --- Дашборд і меню -------------------------------------------------------


def test_dashboard_requires_login(client, db):
    response = client.get(reverse("dashboard"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


def test_dashboard_menu_for_owner(client, owner):
    client.force_login(owner)
    html = client.get(reverse("dashboard")).content.decode()
    for title in ["Дашборд", "Насадження", "Обробки", "Збір", "Фінанси", "Звіти"]:
        assert title in html


def test_dashboard_menu_for_agronomist_hides_owner_items(client, agronomist):
    client.force_login(agronomist)
    response = client.get(reverse("dashboard"))
    html = response.content.decode()
    assert response.status_code == 200
    for title in ["Дашборд", "Насадження", "Обробки", "Збір"]:
        assert title in html
    assert "Фінанси" not in html
    assert "Звіти" not in html


# --- RoleRequiredMixin ----------------------------------------------------


class OwnerOnlyView(RoleRequiredMixin, View):
    allowed_roles = (Role.OWNER,)

    def get(self, request):
        return HttpResponse("ok")


def _call(user):
    request = RequestFactory().get("/owner-only/")
    request.user = user
    return OwnerOnlyView.as_view()(request)


def test_mixin_allows_permitted_role(owner):
    assert _call(owner).status_code == 200


def test_mixin_denies_other_role(agronomist):
    with pytest.raises(PermissionDenied):
        _call(agronomist)


def test_mixin_redirects_anonymous_to_login(db):
    response = _call(AnonymousUser())
    assert response.status_code == 302
    assert reverse("login") in response.url


# --- Адмінка --------------------------------------------------------------


def test_agronomist_has_no_admin_access(client, agronomist):
    client.force_login(agronomist)
    response = client.get("/admin/")
    assert response.status_code == 302
    assert "/admin/login/" in response.url


def test_demo_owner_can_open_user_admin(client, db):
    call_command("seed_demo")
    client.post(reverse("login"), {"username": "owner@example.com", "password": PASSWORD})
    assert client.get("/admin/accounts/user/").status_code == 200
    assert client.get("/admin/accounts/user/add/").status_code == 200
