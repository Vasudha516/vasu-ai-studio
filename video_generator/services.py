"""Helpers shared by API views and job handlers."""
import uuid

from django.conf import settings
from django.core.files import File
from django.core.files.base import ContentFile
from django.utils import timezone

from .models import Asset, GenerationJob
from . import runner


class QuotaExceeded(Exception):
    pass


def check_quota(user):
    start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    used = GenerationJob.objects.filter(user=user, created_at__gte=start).count()
    if used >= settings.DAILY_JOB_LIMIT:
        raise QuotaExceeded(
            f"Daily limit reached ({settings.DAILY_JOB_LIMIT} generations per day). It resets at midnight. "
            "The limit protects the site owner from unexpected provider costs."
        )


def create_job(user, kind, params):
    check_quota(user)
    job = GenerationJob.objects.create(user=user, kind=kind, params=params, message="Waiting to start…")
    runner.enqueue(job.pk)
    return job


def owned_asset(user, asset_id, kinds=None):
    """Return the user's own asset or None. Never returns someone else's file."""
    try:
        qs = Asset.objects.filter(user=user, pk=int(asset_id))
    except (TypeError, ValueError):
        return None
    if kinds:
        qs = qs.filter(kind__in=kinds)
    return qs.first()


def save_asset(user, kind, *, path=None, content=None, ext="", title="", text="", data=None, is_demo=False, consent=False):
    asset = Asset(user=user, kind=kind, title=title[:160], text=text, data=data or {}, is_demo=is_demo, consent_confirmed=consent)
    name = f"{uuid.uuid4().hex}.{ext.lstrip('.')}" if ext else f"{uuid.uuid4().hex}"
    if path:
        with open(path, "rb") as fh:
            asset.file.save(name, File(fh), save=False)
    elif content is not None:
        asset.file.save(name, ContentFile(content), save=False)
    if asset.file:
        asset.size = asset.file.size
    else:
        asset.size = len(text.encode("utf-8"))
    asset.save()
    return asset
