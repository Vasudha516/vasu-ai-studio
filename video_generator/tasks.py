try:
    from celery import shared_task

    @shared_task(name="video_generator.run_job")
    def run_job_task(job_id):
        from .runner import run_job

        run_job(job_id)

except ImportError:  # Celery not installed; threads are used instead
    run_job_task = None
