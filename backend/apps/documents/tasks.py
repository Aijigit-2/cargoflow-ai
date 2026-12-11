from celery import shared_task

from . import services


# Routed to the "ocr" queue (CELERY_TASK_ROUTES "ml.*"), which only the ocr-worker container consumes.
@shared_task(name="ml.process_document", acks_late=True, ignore_result=True)
def process_document_task(document_id: int) -> None:
    services.process_document(document_id)
