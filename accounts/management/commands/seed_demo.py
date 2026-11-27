"""Команда seed_demo: демо-користувачі й демо-дані саду, обробок, збору й фінансів.

Застереження: усі дані умовні й демонстраційні. Сорти, обсяги, ставки, ціни,
витрати й періоди очікування препаратів підібрано вручну для показу роботи
системи; це не реальні дані господарства й не нормативні значення.

Дати зборів, обробок, продажів і витрат прив'язані до календаря садівництва
поточного й минулого року (збори в період дозрівання сорту, обробки навесні
й перед збором). Записи з датою, що ще не настала, пропускаються. Лише осінні
обробки мають дату «сьогодні мінус N днів», щоб на дату запуску частина
насаджень була заблокована періодом очікування. Повторний запуск записів не дублює.
"""

from django.core.management.base import BaseCommand

from accounts.models import Role
from accounts.services import DEMO_PASSWORD, create_demo_users
from finance.services import create_demo_finance
from harvest.services import create_demo_harvests
from orchard.services import create_demo_orchard
from treatments.services import create_demo_treatments


class Command(BaseCommand):
    help = "Створює демо-користувачів (власник і агроном), демо-дані саду, обробок, збору й фінансів."

    def handle(self, *args, **options):
        users = create_demo_users()
        for user, created in users:
            status = "створено" if created else "оновлено"
            self.stdout.write(f"{user.email} ({user.get_role_display()}): {status}")
        created = create_demo_orchard()
        self.stdout.write(
            f"Сад: нових ділянок {created['plots']}, сортів {created['varieties']}, "
            f"насаджень {created['plantings']}"
        )
        agronomist = next(user for user, _ in users if user.role == Role.AGRONOMIST)
        created = create_demo_treatments(author=agronomist)
        self.stdout.write(
            f"Обробки: нових препаратів {created['products']}, обробок {created['treatments']}"
        )
        created = create_demo_harvests(author=agronomist)
        self.stdout.write(
            f"Збір: нових працівників {created['workers']}, зборів {created['harvests']}, "
            f"пропущено через період очікування {created['skipped']}"
        )
        owner = next(user for user, _ in users if user.role == Role.OWNER)
        created = create_demo_finance(author=owner)
        self.stdout.write(
            f"Фінанси: нових витрат {created['expenses']}, продажів {created['sales']}"
        )
        self.stdout.write(self.style.SUCCESS(f"Готово. Пароль для всіх: {DEMO_PASSWORD}"))
