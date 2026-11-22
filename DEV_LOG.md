# Журнал розробки

## Етап 1. Каркас проєкту, користувачі та ролі (22.11.2026)

### Що зроблено
- Створено Django-проєкт `config` (Django 5.2.19, Python 3.12) і застосунок `accounts`.
- Налаштування: SQLite (`db.sqlite3`), мова `uk`, часовий пояс `Europe/Kyiv`, `AUTH_USER_MODEL = 'accounts.User'`.
- Кастомна модель `User`: вхід за email (`USERNAME_FIELD = "email"`), поля `full_name`, `role` (owner / agronomist), `is_active`, `is_staff`, `date_joined`. Поля `username` немає.
- Адмінка для `User`: список, фільтри за роллю й активністю, пошук за email і ПІБ, форма створення з email, ПІБ, роллю та паролем.
- Сторінки входу (`/login/`) і виходу (`/logout/`, лише POST). Реєстрації немає.
- Базовий шаблон `templates/base.html`: Tailwind через CDN, HTMX 2.0.4 з unpkg, бічне меню, на телефоні меню ховається за кнопкою.
- `RoleRequiredMixin` для class-based views.
- Дашборд-заглушка (`/`), куди потрапляє користувач після входу.
- Команда `seed_demo`: створює `owner@example.com` і `agronomist@example.com` з паролем `demo12345`.
- Шаблон `templates/403.html` для заборони доступу.
- Тести: 21 тест (pytest-django).

### Файли
- `config/settings.py`, `config/urls.py`
- `accounts/models.py`: `Role`, `UserManager`, `User`
- `accounts/admin.py`: `UserAdmin`
- `accounts/services.py`: `MENU_ITEMS`, `menu_for_user`, `user_has_role`, `create_demo_users`
- `accounts/mixins.py`: `RoleRequiredMixin`
- `accounts/context_processors.py`: передає меню в усі шаблони
- `accounts/views.py`, `accounts/urls.py`: дашборд, вхід, вихід
- `accounts/management/commands/seed_demo.py`
- `accounts/tests/test_services.py`, `accounts/tests/test_access.py`
- `templates/base.html`, `templates/registration/login.html`, `templates/403.html`, `accounts/templates/accounts/dashboard.html`
- `pytest.ini`, `requirements.txt`, `.gitignore`

### Рішення та чому
- **`AbstractBaseUser` + `PermissionsMixin` замість `AbstractUser`**: у `AbstractUser` є `username`, `first_name`, `last_name`, які за завданням не потрібні; потрібні лише email і `full_name`.
- **Розподіл меню за ролями** (у завданні не було вказано, вибрано як припущення): агроном бачить Дашборд, Насадження, Обробки, Збір; власник бачить усе, а також Фінанси та Звіти. Перелік задано в одному місці (`MENU_ITEMS` у `accounts/services.py`), тож змінити його легко.
- **Пункти меню розділів, яких ще немає**, показано неактивними (без посилання). Посилання з'являться, коли буде реалізовано відповідні застосунки.
- **Меню формує сервіс `menu_for_user`, а context processor лише викликає його**: бізнес-логіка лежить у `services.py`, як вимагає CLAUDE.md, і її можна тестувати окремо.
- **`RoleRequiredMixin`**: неавтентифікованого користувача перенаправляє на вхід, автентифікованого з іншою роллю отримує 403 (`PermissionDenied`). Суперкористувач не має окремого обходу, усе вирішує роль.
- **Демо-власник має `is_staff` і `is_superuser`**, бо саме власник створює користувачів через адмінку. Агроном доступу до адмінки не має. `createsuperuser` за замовчуванням ставить роль owner.
- **`seed_demo` ідемпотентна**: повторний запуск не дублює користувачів, а оновлює дані й скидає пароль на `demo12345`.
- **Вихід лише через POST**: Django 5 не підтримує вихід через GET, тому в меню є кнопка у формі з CSRF-токеном.
- **Мобільне меню на чистому JS** (одне `onclick`), бо Alpine.js за стеком не використовуємо.
- Для HTMX у `<body>` додано заголовок `X-CSRFToken`, щоб майбутні POST-запити HTMX проходили CSRF-перевірку.

### Як перевірити
```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo
.venv/bin/pytest            # 21 passed
.venv/bin/python manage.py runserver
```
Вручну: відкрити http://127.0.0.1:8000/, увійти як `owner@example.com` / `demo12345` (видно 6 пунктів меню, працює `/admin/`), вийти, увійти як `agronomist@example.com` (немає «Фінанси» і «Звіти», `/admin/` не пускає). Звузити вікно до ширини телефона: меню відкривається кнопкою у верхній панелі.
