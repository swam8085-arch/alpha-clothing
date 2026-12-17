import os
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model


class Command(BaseCommand):
    help = "Create the Live Admin account"

    def handle(self, *args, **kwargs):
        User = get_user_model()

        username = "AZAD"
        password = os.environ.get("ADMIN_PASSWORD")
        email = os.environ.get("ADMIN_EMAIL", "")

        if not password:
            raise CommandError("ADMIN_PASSWORD environment variable is missing.")

        if User.objects.filter(username=username).exists():
            self.stdout.write("AZAD account already exists.")
            return

        User.objects.create_superuser(
            username=username,
            email=email,
            password=password
        )

        self.stdout.write(self.style.SUCCESS("AZAD admin created successfully."))