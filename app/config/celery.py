import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app.config.settings")
app = Celery("srtcheck_report")
app.conf.broker_url = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
app.conf.task_always_eager = os.getenv("APP_ENV", "dev") == "test"
app.autodiscover_tasks()
