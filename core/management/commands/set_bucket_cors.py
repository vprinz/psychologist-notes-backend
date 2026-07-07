from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core import storage


class Command(BaseCommand):
    help = (
        "Ставит CORS на S3-бакет под браузерный presigned-upload с фронта. "
        "Origins берутся из CORS_ALLOWED_ORIGINS — те же, что разрешает Django."
    )

    def handle(self, *args, **options):
        origins = settings.CORS_ALLOWED_ORIGINS
        if not origins:
            raise CommandError("CORS_ALLOWED_ORIGINS пуст — нечего разрешать")
        if not settings.S3_BUCKET:
            raise CommandError("S3_BUCKET не задан")

        storage.put_bucket_cors(origins)
        self.stdout.write(
            self.style.SUCCESS(
                f"CORS на бакете {settings.S3_BUCKET} настроен для: "
                f"{', '.join(origins)}"
            )
        )
