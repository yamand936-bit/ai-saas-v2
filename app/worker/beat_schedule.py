from celery.schedules import crontab
from app.worker.celery_app import celery_app

celery_app.conf.beat_schedule = {
    # 'daily_summary': {
    #     'task': 'app.worker.tasks.email_tasks.send_email',
    #     'schedule': crontab(hour=8, minute=0),
    #     'args': ('admin@test.com', 'Daily Report', 'summary_template', {})
    # }
}
