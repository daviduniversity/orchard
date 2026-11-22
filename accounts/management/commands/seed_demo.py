from django.core.management.base import BaseCommand

from accounts.services import DEMO_PASSWORD, create_demo_users


class Command(BaseCommand):
    help = "Створює демо-користувачів (власник і агроном)."

    def handle(self, *args, **options):
        for user, created in create_demo_users():
            status = "створено" if created else "оновлено"
            self.stdout.write(f"{user.email} ({user.get_role_display()}): {status}")
        self.stdout.write(self.style.SUCCESS(f"Готово. Пароль для всіх: {DEMO_PASSWORD}"))
