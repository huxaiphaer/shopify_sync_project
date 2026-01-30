"""Celery application for async order processing."""
import os
from celery import Celery
from celery.schedules import crontab

# Get Redis URL from environment
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Create Celery app
app = Celery(
    "shopify_everstox",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["shopify_connector.tasks"],
)

# Celery configuration
app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    result_expires=3600,  # 1 hour
)

# Periodic tasks configuration
app.conf.beat_schedule = {
    "sync-orders-every-hour": {
        "task": "shopify_connector.tasks.sync_orders_task",
        "schedule": crontab(minute=0),  # Run every hour at minute 0
        "args": (),
    },
    # Example: Run every 15 minutes during business hours
    # "sync-orders-business-hours": {
    #     "task": "shopify_connector.tasks.sync_orders_task",
    #     "schedule": crontab(minute="*/15", hour="9-17"),
    #     "args": (),
    # },
}

if __name__ == "__main__":
    app.start()
