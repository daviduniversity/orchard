import pytest

from accounts.models import Role, User
from accounts.services import DEMO_PASSWORD, create_demo_users, menu_for_user, user_has_role


def titles(items):
    return [item["title"] for item in items]


@pytest.mark.django_db
def test_menu_owner_sees_all_sections():
    owner = User.objects.create_user("o@example.com", "pass", full_name="O", role=Role.OWNER)
    assert titles(menu_for_user(owner)) == [
        "Дашборд", "Насадження", "Обробки", "Збір", "Фінанси", "Звіти",
    ]


@pytest.mark.django_db
def test_menu_agronomist_does_not_see_finance_and_reports():
    agro = User.objects.create_user("a@example.com", "pass", full_name="A", role=Role.AGRONOMIST)
    result = titles(menu_for_user(agro))
    assert result == ["Дашборд", "Насадження", "Обробки", "Збір"]
    assert "Фінанси" not in result
    assert "Звіти" not in result


def test_menu_anonymous_is_empty():
    from django.contrib.auth.models import AnonymousUser

    assert menu_for_user(AnonymousUser()) == []


@pytest.mark.django_db
def test_user_has_role():
    agro = User.objects.create_user("a@example.com", "pass", full_name="A", role=Role.AGRONOMIST)
    assert user_has_role(agro, {Role.AGRONOMIST})
    assert not user_has_role(agro, {Role.OWNER})


@pytest.mark.django_db
def test_create_demo_users_creates_two_users_with_password():
    result = create_demo_users()
    assert [created for _, created in result] == [True, True]

    owner = User.objects.get(email="owner@example.com")
    agro = User.objects.get(email="agronomist@example.com")
    assert owner.role == Role.OWNER and owner.is_staff and owner.is_superuser
    assert agro.role == Role.AGRONOMIST and not agro.is_staff and not agro.is_superuser
    assert owner.check_password(DEMO_PASSWORD)
    assert agro.check_password(DEMO_PASSWORD)


@pytest.mark.django_db
def test_create_demo_users_is_idempotent_and_resets_password():
    create_demo_users()
    owner = User.objects.get(email="owner@example.com")
    owner.set_password("changed")
    owner.save()

    result = create_demo_users()
    assert [created for _, created in result] == [False, False]
    assert User.objects.count() == 2
    owner.refresh_from_db()
    assert owner.check_password(DEMO_PASSWORD)


@pytest.mark.django_db
def test_create_superuser_defaults_to_owner_role():
    user = User.objects.create_superuser("admin@example.com", "pass", full_name="Admin")
    assert user.role == Role.OWNER


@pytest.mark.django_db
def test_menu_plantings_item_is_active_with_subitems():
    agro = User.objects.create_user("a@example.com", "pass", full_name="A", role=Role.AGRONOMIST)
    item = next(i for i in menu_for_user(agro) if i["title"] == "Насадження")
    assert item["url_name"] == "orchard:planting_list"
    assert titles(item["children"]) == ["Насадження", "Сорти", "Ділянки"]


@pytest.mark.django_db
def test_menu_treatments_item_is_active_with_subitems():
    agro = User.objects.create_user("a@example.com", "pass", full_name="A", role=Role.AGRONOMIST)
    item = next(i for i in menu_for_user(agro) if i["title"] == "Обробки")
    assert item["url_name"] == "treatments:treatment_list"
    assert titles(item["children"]) == ["Журнал обробок", "Препарати"]


@pytest.mark.django_db
def test_menu_harvest_item_is_active_with_subitems():
    agro = User.objects.create_user("a@example.com", "pass", full_name="A", role=Role.AGRONOMIST)
    item = next(i for i in menu_for_user(agro) if i["title"] == "Збір")
    assert item["url_name"] == "harvest:harvest_list"
    assert titles(item["children"]) == ["Журнал збору", "Працівники", "Виплати"]


@pytest.mark.django_db
def test_menu_finance_item_is_active_with_subitems():
    owner = User.objects.create_user("o@example.com", "pass", full_name="O", role=Role.OWNER)
    item = next(i for i in menu_for_user(owner) if i["title"] == "Фінанси")
    assert item["url_name"] == "finance:expense_list"
    assert titles(item["children"]) == ["Витрати", "Реалізація"]


@pytest.mark.django_db
def test_menu_reports_item_is_active_with_subitems():
    owner = User.objects.create_user("o@example.com", "pass", full_name="O", role=Role.OWNER)
    item = next(i for i in menu_for_user(owner) if i["title"] == "Звіти")
    assert item["url_name"] == "reports:harvest"
    assert titles(item["children"]) == ["Урожай за сортами", "Виплати працівникам", "Прибутковість"]
