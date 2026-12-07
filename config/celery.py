"""Optional Celery app. Only used when CELERY_BROKER_URL is set (needs Redis).

Without it, jobs run in background threads (see video_generator/runner.py).
"""
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

try:
    from celery import Celery

    app = Celery("vasu")
    app.config_from_object("django.conf:settings", namespace="CELERY")
    app.autodiscover_tasks()
except ImportError:  # Celery not installed: threads are used instead
    app = None
