from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from video_generator.models import GenerationJob


class Command(BaseCommand):
    help = "Mark jobs stuck in queued/running (e.g. after a server restart) as failed so users can retry."

    def add_arguments(self, parser):
        parser.add_argument("--minutes", type=int, default=30)

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(minutes=options["minutes"])
        n = GenerationJob.objects.filter(
            status__in=[GenerationJob.QUEUED, GenerationJob.RUNNING], updated_at__lt=cutoff
        ).update(status=GenerationJob.FAILED, message="This job was interrupted. Please try again.")
        self.stdout.write(f"Marked {n} stale job(s) as failed.")
