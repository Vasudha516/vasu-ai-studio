from django.conf import settings
from django.core.management.base import BaseCommand

from ai_services.samples import make_samples


class Command(BaseCommand):
    help = "Create the public DEMO sample videos in static/samples/"

    def handle(self, *args, **options):
        for path in make_samples(str(settings.BASE_DIR / "static" / "samples")):
            self.stdout.write(f"created {path}")
