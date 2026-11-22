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

## Етап 2. Довідники та структура саду (22.11.2026)

### Що зроблено
- Створено застосунок `orchard` із моделями:
  - `Variety` (сорт): `name` (унікальний), `culture` (черешня, абрикос, персик, яблуня, слива, груша, інше), `ripening_period` (текст), `notes`.
  - `Plot` (ділянка): `name` (унікальний), `area_ha` (Decimal, > 0), `description`.
  - `Planting` (насадження): `plot` і `variety` (FK, `PROTECT`), `rootstock`, `planting_year` (1950..поточний рік), `tree_count` (>= 1), `notes`; унікальна комбінація (ділянка, сорт, рік садіння); властивість `age`.
- Адмінка для всіх трьох моделей (список, фільтри, пошук).
- Сторінки (CBV, ролі owner і agronomist через `RoleRequiredMixin`):
  - сорти, ділянки, насадження: список, додавання, редагування, видалення;
  - видалення запису, який використовується, показує повідомлення «Неможливо видалити … запис використовується (пов'язаних насаджень: N)» замість помилки 500;
  - список насаджень: таблиця (ділянка, сорт, культура, підщепа, рік, вік, кількість дерев), фільтр за культурою й ділянкою через HTMX, рядок «Усього дерев»;
  - сторінка ділянки: площа, опис, таблиця її насаджень і сумарна кількість дерев.
- Пункт меню «Насадження» активовано, під ним підпункти «Насадження», «Сорти», «Ділянки».
- `seed_demo` додатково створює 3 ділянки, 10 сортів (3 черешні, 2 абрикоса, 2 персика, 3 яблуні) і 10 насаджень.
- Повідомлення про помилки в базовому шаблоні показано червоним, решта як і раніше синім.
- Тести: 73 тести разом з етапом 1 (додано 52: моделі, сервіси, сторінки, меню).

### Файли
- `orchard/models.py`: `Culture`, `Variety`, `Plot`, `Planting`, `current_year`
- `orchard/migrations/0001_initial.py`
- `orchard/admin.py`
- `orchard/services.py`: `filter_plantings`, `plot_plantings`, `total_trees`, `delete_object`, `create_demo_orchard` і демо-дані
- `orchard/forms.py`: `VarietyForm`, `PlotForm`, `PlantingForm`, `PlantingFilterForm`
- `orchard/views.py`, `orchard/urls.py` (префікс `/orchard/`, простір імен `orchard`)
- `orchard/templates/orchard/`: `planting_list.html`, `partials/planting_table.html`, `variety_list.html`, `plot_list.html`, `plot_detail.html`, `form.html`, `confirm_delete.html`
- `orchard/tests/`: `conftest.py`, `test_models.py`, `test_services.py`, `test_views.py`
- Змінено: `config/settings.py`, `config/urls.py`, `accounts/services.py` (меню), `accounts/management/commands/seed_demo.py`, `templates/base.html`, `accounts/tests/test_services.py`

### Рішення та чому
- **Обмеження і в моделі, і в базі**: валідатори полів дають зрозумілі помилки у формах, а `CheckConstraint` (`tree_count >= 1`, `area_ha > 0`, `planting_year >= 1950`) і `UniqueConstraint` не дають записати некоректні дані в обхід форм. Повідомлення обмежень українською.
- **Верхня межа року садіння** задана callable-валідатором `MaxValueValidator(current_year)`, а не обмеженням бази, бо поточний рік змінюється, а обмеження в міграції було б фіксованим.
- **Вік** рахується як «поточний рік мінус рік садіння» (`timezone.localdate()`), бо відома лише дата садіння з точністю до року.
- **Видалення через `services.delete_object`**: сервіс ловить `ProtectedError` і повертає текст повідомлення; спільний `ProtectedDeleteView` показує його через `messages` і повертає на список. Логіка видалення лежить у сервісі, і її можна тестувати окремо.
- **HTMX-фільтр**: форма надсилає `hx-get` при зміні поля, view за заголовком `HX-Request` повертає лише шаблон таблиці `partials/planting_table.html`, і він замінює `#planting-table`. `hx-push-url` зберігає фільтр в адресі, тому сторінку з фільтром можна оновити або поділитися посиланням. Без JS форма працює як звичайний GET-запит (кнопка в `<noscript>`).
- **Та сама таблиця на сторінці ділянки** (через `include` з `hide_plot=True`), щоб не дублювати розмітку.
- **Меню**: у `MENU_ITEMS` додано ключ `children`. Батьківський пункт веде на список насаджень і не підсвічується, підсвічується підпункт, якщо його адреса є початком поточної (так «Ділянки» лишаються активними і на сторінці ділянки чи формі редагування).
- **Спільні шаблони `form.html` і `confirm_delete.html`** для всіх трьох моделей, бо форми однотипні.
- **Демо-дані ідемпотентні** (`get_or_create` за назвою, для насаджень за ділянкою, сортом і роком): повторний `seed_demo` нічого не дублює і не перезаписує змінені вручну записи.
- **Тести сторінок** (`test_views.py`) додано, щоб перевірити вимоги, які не покриваються сервісами: доступ ролей, HTMX-відповідь лише з таблицею, повідомлення замість 500 при видаленні.

### Як перевірити
```bash
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo
.venv/bin/pytest            # 73 passed
.venv/bin/python manage.py runserver
```
Вручну: увійти як `agronomist@example.com` / `demo12345`, у меню «Насадження» → «Насадження». У таблиці 10 насаджень, «Усього дерев: 3740». Змінити фільтр «Культура» на «Черешня»: таблиця оновлюється без перезавантаження, підсумок 850, адреса змінюється на `?culture=cherry&plot=`. «Ділянки» → відкрити ділянку: її насадження і сума дерев. Спробувати видалити ділянку чи сорт, що мають насадження: з'являється червоне повідомлення, запис лишається. Спробувати додати насадження з тією самою ділянкою, сортом і роком, кількістю дерев 0 або роком 1949: форма показує помилки. В адмінці (`owner@example.com`) є розділ «Сад» із трьома моделями.
