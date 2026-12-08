from email import policy
from email.parser import BytesParser
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Show the latest local preview email."

    def handle(self, *args, **options):
        if not settings.DEBUG or settings.EMAIL_MODE != "file":
            raise CommandError("This command is available in local file email mode.")
        files = list(Path(settings.EMAIL_FILE_PATH).glob("*.log"))
        if not files:
            raise CommandError("No local email yet. Request a booking code first.")
        latest = max(files, key=lambda path: path.stat().st_mtime_ns)
        message = BytesParser(policy=policy.default).parsebytes(latest.read_bytes())
        self.stdout.write(f"{message['Subject']}\nTo: {message['To']}\n")
        self.stdout.write(message.get_body(preferencelist=("plain",)).get_content())
        for item in message.iter_attachments():
            self.stdout.write(f"Attachment: {item.get_filename()}")
