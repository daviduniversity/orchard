from django.core.management.base import BaseCommand

from accounts.services import DEMO_PASSWORD, create_demo_users
from orchard.services import create_demo_orchard


class Command(BaseCommand):
    help = "Створює демо-користувачів (власник і агроном) і демо-дані саду."

    def handle(self, *args, **options):
        for user, created in create_demo_users():
            status = "створено" if created else "оновлено"
            self.stdout.write(f"{user.email} ({user.get_role_display()}): {status}")
        created = create_demo_orchard()
        self.stdout.write(
            f"Сад: нових ділянок {created['plots']}, сортів {created['varieties']}, "
            f"насаджень {created['plantings']}"
        )
        self.stdout.write(self.style.SUCCESS(f"Готово. Пароль для всіх: {DEMO_PASSWORD}"))
