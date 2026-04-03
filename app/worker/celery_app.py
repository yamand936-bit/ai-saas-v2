from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    # Reliability: only ack after the task completes, not on receipt
    task_acks_late=True,
    # Reliability: fetch one task at a time — prevents starvation on long AI calls
    worker_prefetch_multiplier=1,
)
