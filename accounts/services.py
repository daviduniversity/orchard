"""Бізнес-логіка застосунку accounts."""

from .models import Role, User

# Пункти бічного меню. url_name = None означає, що розділ ще не реалізовано.
# roles: які ролі бачать пункт; children: підпункти (бачать ті самі ролі).
MENU_ITEMS = [
    {"title": "Дашборд", "url_name": "dashboard", "roles": {Role.OWNER, Role.AGRONOMIST}},
    {
        "title": "Насадження",
        "url_name": "orchard:planting_list",
        "roles": {Role.OWNER, Role.AGRONOMIST},
        "children": [
            {"title": "Насадження", "url_name": "orchard:planting_list"},
            {"title": "Сорти", "url_name": "orchard:variety_list"},
            {"title": "Ділянки", "url_name": "orchard:plot_list"},
        ],
    },
    {
        "title": "Обробки",
        "url_name": "treatments:treatment_list",
        "roles": {Role.OWNER, Role.AGRONOMIST},
        "children": [
            {"title": "Журнал обробок", "url_name": "treatments:treatment_list"},
            {"title": "Препарати", "url_name": "treatments:product_list"},
        ],
    },
    {
        "title": "Збір",
        "url_name": "harvest:harvest_list",
        "roles": {Role.OWNER, Role.AGRONOMIST},
        "children": [
            {"title": "Журнал збору", "url_name": "harvest:harvest_list"},
            {"title": "Працівники", "url_name": "harvest:worker_list"},
            {"title": "Виплати", "url_name": "harvest:payouts"},
        ],
    },
    {
        "title": "Фінанси",
        "url_name": "finance:expense_list",
        "roles": {Role.OWNER},
        "children": [
            {"title": "Витрати", "url_name": "finance:expense_list"},
            {"title": "Реалізація", "url_name": "finance:sale_list"},
        ],
    },
    {
        "title": "Звіти",
        "url_name": "reports:harvest",
        "roles": {Role.OWNER},
        "children": [
            {"title": "Урожай за сортами", "url_name": "reports:harvest"},
            {"title": "Виплати працівникам", "url_name": "reports:payouts"},
            {"title": "Прибутковість", "url_name": "reports:profitability"},
        ],
    },
]

DEMO_PASSWORD = "demo12345"
DEMO_USERS = [
    {"email": "owner@example.com", "full_name": "Демо Власник", "role": Role.OWNER},
    {"email": "agronomist@example.com", "full_name": "Демо Агроном", "role": Role.AGRONOMIST},
]


def user_has_role(user, roles):
    """Чи автентифікований користувач і чи належить його роль до переданих."""
    return bool(user and user.is_authenticated and user.role in roles)


def menu_for_user(user):
    """Повертає пункти меню, доступні ролі користувача."""
    if not (user and user.is_authenticated):
        return []
    return [item for item in MENU_ITEMS if user.role in item["roles"]]


def create_demo_users():
    """Створює або оновлює демо-користувачів. Повертає список (user, created)."""
    result = []
    for data in DEMO_USERS:
        is_owner = data["role"] == Role.OWNER
        user, created = User.objects.update_or_create(
            email=data["email"],
            defaults={
                "full_name": data["full_name"],
                "role": data["role"],
                "is_active": True,
                # Власник керує користувачами через адмінку.
                "is_staff": is_owner,
                "is_superuser": is_owner,
            },
        )
        user.set_password(DEMO_PASSWORD)
        user.save(update_fields=["password"])
        result.append((user, created))
    return result
