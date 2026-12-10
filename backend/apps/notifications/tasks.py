from celery import shared_task

from . import services


@shared_task(name="notifications.dispatch_status_event", acks_late=True, ignore_result=True)
def dispatch_status_event_task(event_id: int) -> None:
    services.dispatch_status_event(event_id)


@shared_task(
    bind=True,
    name="notifications.send_email",
    acks_late=True,
    ignore_result=True,
    max_retries=services.MAX_EMAIL_ATTEMPTS,
)
def send_email_task(self, delivery_id: int) -> None:
    if services.send_email(delivery_id) == "retry":
        # 1, 2, 4 minutes between attempts.
        raise self.retry(countdown=60 * 2 ** (self.request.retries))
