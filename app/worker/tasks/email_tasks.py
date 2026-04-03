import logging
from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)

@celery_app.task(bind=True, max_retries=3)
def send_email(self, to: str, subject: str, template: str, context: dict):
    try:
        logger.info(f"Sending email '{subject}' to {to} using template: {template}")
        # Insert SMTP dispatch logic
        return {"status": "sent", "to": to, "subject": subject}
    except Exception as exc:
        logger.error("Failed to send email", exc_info=True)
        try:
            self.retry(exc=exc, countdown=30)
        except self.MaxRetriesExceededError:
            logger.error(f"Dead-lettering email to {to}")
            # Insert dead-letter storage logic here
            raise
