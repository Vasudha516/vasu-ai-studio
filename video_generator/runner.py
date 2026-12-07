"""Runs generation jobs.

Simple mode (default, no Redis): each job runs in a background thread inside the web process.
Celery mode: set CELERY_BROKER_URL (Redis) and run a worker, see README.
Tests: JOBS_EAGER=True runs the job immediately.

Honest status tracking: a job only becomes "succeeded" when a real result file/record was saved.
"""
import logging
import tempfile
import threading
import traceback

from django.conf import settings
from django.db import close_old_connections, transaction

from ai_services.base import ProviderError
from ai_services.media_tools import MediaError

log = logging.getLogger(__name__)


def enqueue(job_id):
    if settings.JOBS_EAGER:
        run_job(job_id)
    elif settings.USE_CELERY:
        from .tasks import run_job_task

        transaction.on_commit(lambda: run_job_task.delay(job_id))
    else:
        transaction.on_commit(lambda: threading.Thread(target=_thread_main, args=(job_id,), daemon=True).start())


def _thread_main(job_id):
    try:
        run_job(job_id)
    finally:
        close_old_connections()


def _fail(job, user_message, detail=""):
    job.status = job.FAILED
    job.message = user_message[:240]
    job.error = detail[:5000]
    job.save()


def run_job(job_id):
    from . import handlers
    from .models import GenerationJob

    try:
        job = GenerationJob.objects.get(pk=job_id)
    except GenerationJob.DoesNotExist:
        return
    if job.status != GenerationJob.QUEUED:
        return  # already running/finished: never run twice
    job.status = GenerationJob.RUNNING
    job.message = "Starting…"
    job.save()
    handler = handlers.HANDLERS.get(job.kind)
    if handler is None:
        return _fail(job, "This kind of job is not supported.", f"no handler for {job.kind}")
    try:
        with tempfile.TemporaryDirectory(prefix="vasu_") as tmp:  # temp files are always cleaned up
            asset = handler(job, tmp)
        job.refresh_from_db()
        job.status = GenerationJob.SUCCEEDED
        job.progress = 100
        job.message = "Done"
        if asset is not None:
            job.result_asset = asset
        job.save()
    except ProviderError as exc:
        _fail(job, str(exc), traceback.format_exc())
    except MediaError as exc:
        log.warning("Media error in job %s: %s", job_id, exc)
        _fail(job, "Video/audio processing failed. Please try again with different files.", str(exc))
    except Exception:
        log.exception("Job %s crashed", job_id)
        _fail(job, "Something went wrong while generating. Please try again.", traceback.format_exc())
