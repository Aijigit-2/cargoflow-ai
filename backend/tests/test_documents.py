from unittest import mock

import pytest
from django.urls import reverse

from apps.documents import services
from apps.documents.models import Document
from apps.organizations.models import Role
from apps.shipments.models import Shipment
from ml.engine import OcrUnavailable

from .documents_helpers import FakeEngine, png, text_pdf, upload
from .factories import CustomerFactory, make_shipment

pytestmark = pytest.mark.django_db
TASK = "apps.documents.tasks.process_document_task.delay"


@pytest.fixture
def manager(client_for, org_a, member):
    return client_for(member(org_a, Role.MANAGER).user)


def post_file(client, data, name="invoice.pdf", **extra):
    return client.post(reverse("document-list"), {"file": upload(data, name), **extra}, format="multipart")


def uploaded(client, data=None, name="invoice.pdf"):
    with mock.patch(TASK):
        response = post_file(client, data or text_pdf(), name)
    assert response.status_code == 201, response.json()
    return Document.objects.get(pk=response.json()["id"])


def test_upload_stores_privately_and_queues_ocr_after_commit(manager, org_a, django_capture_on_commit_callbacks):
    with mock.patch(TASK) as delay, django_capture_on_commit_callbacks(execute=True):
        response = post_file(manager, text_pdf(), "../../etc/Инвойс\x00 декабрь.pdf")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "QUEUED" and body["page_count"] == 1
    assert body["original_name"] == "Инвойс декабрь.pdf"
    document = Document.objects.get(pk=body["id"])
    assert document.file.name.startswith(f"org-{org_a.pk}/documents/")
    assert document.file.name.endswith("/original.pdf")
    delay.assert_called_once_with(document.pk)


@pytest.mark.parametrize(
    ("data", "name", "reason"),
    [
        (b"%PDF-1.7 broken", "x.pdf", "invalid_pdf"),
        (b"hello, I am a text file", "x.pdf", "unsupported_format"),
        (b"MZ\x90\x00 executable", "photo.jpg", "unsupported_format"),
    ],
)
def test_invalid_files_are_rejected_by_content(manager, data, name, reason):
    response = post_file(manager, data, name)
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == reason
    assert not Document.objects.exists()


def test_page_limit_password_and_size(manager, settings):
    settings.MAX_DOCUMENT_PAGES = 2
    assert post_file(manager, text_pdf(pages=3)).json()["error"]["details"]["file"].startswith("Слишком много страниц")
    assert "паролем" in post_file(manager, text_pdf(password="secret")).json()["error"]["details"]["file"]
    settings.MAX_DOCUMENT_SIZE_MB = 0
    assert post_file(manager, text_pdf()).json()["error"]["reason"] == "file_too_large"


def test_text_pdf_is_read_without_ocr_and_never_creates_a_shipment(manager, org_a):
    document = uploaded(manager)
    before = Shipment.objects.count()
    engine = FakeEngine()
    services.process_document(document.pk, engine_factory=lambda: engine)

    document.refresh_from_db()
    assert document.status == "NEEDS_REVIEW"
    assert document.doc_type == "INVOICE"
    assert engine.calls == 0  # the text layer was used, OCR models were not needed
    assert document.ocr.engine == "pdf-text" and document.ocr.mean_confidence == 1.0
    assert document.pages.get().source == "pdf-text"
    values = dict(document.fields.values_list("name", "value"))
    assert values["gross_weight_kg"] == "1250.5" and values["pieces"] == "12"
    # Rule 10: OCR only suggests
    assert Shipment.objects.count() == before
    assert document.shipment is None


def test_image_goes_through_ocr_engine(manager):
    document = uploaded(manager, png(), "scan.png")
    engine = FakeEngine(confidence=0.8)
    services.process_document(document.pk, engine_factory=lambda: engine)
    document.refresh_from_db()
    assert engine.calls == 1
    assert (document.status, document.ocr.engine, document.ocr.mean_confidence) == ("NEEDS_REVIEW", "fake-ocr", 0.8)
    field = document.fields.get(name="gross_weight_kg")
    assert field.confidence == round(0.8 * 0.9, 3) and field.page == 1 and len(field.bbox) == 4


def test_processing_is_idempotent(manager):
    document = uploaded(manager)
    assert services.process_document(document.pk) is not None
    assert services.process_document(document.pk) is None  # re-delivered task does nothing
    document.refresh_from_db()
    assert document.attempts == 1


def test_missing_ocr_models_fail_clearly_and_can_be_retried(manager, django_capture_on_commit_callbacks):
    document = uploaded(manager, png(), "scan.png")

    def unavailable():
        raise OcrUnavailable("Не удалось загрузить модели PaddleOCR: no network")

    services.process_document(document.pk, engine_factory=unavailable)
    body = manager.get(reverse("document-detail", args=[document.pk])).json()
    assert body["status"] == "FAILED" and "PaddleOCR" in body["error"]

    with mock.patch(TASK) as delay, django_capture_on_commit_callbacks(execute=True):
        assert manager.post(reverse("document-reprocess", args=[document.pk])).json()["status"] == "QUEUED"
    delay.assert_called_once_with(document.pk)


def test_blank_scan_fails_with_hint(manager):
    document = uploaded(manager, png(), "blank.png")
    services.process_document(document.pk, engine_factory=lambda: FakeEngine(lines=[]))
    document.refresh_from_db()
    assert document.status == "FAILED" and "Текст не найден" in document.error


def processed(manager, data=None):
    document = uploaded(manager, data)
    services.process_document(document.pk)
    return document


def shipment_payload(org, **overrides):
    data = {
        "customer": CustomerFactory(organization=org).pk,
        "description": "Обувь",
        "sender_name": "Yiwu Shoes Trading Co., Ltd",
        "recipient_name": "Эрлан Асанов",
        "recipient_phone": "+996555123456",
        "origin_country": "CN",
        "origin_city": "Yiwu",
        "destination_country": "KG",
        "destination_city": "Бишкек",
        "weight_kg": "1250.5",
        "pieces": 12,
    }
    data.update(overrides)
    return data


def test_confirm_creates_shipment_from_reviewed_values(manager, org_a):
    document = processed(manager)
    response = manager.post(
        reverse("document-confirm", args=[document.pk]),
        {"doc_type": "INVOICE", "action": "create", "shipment": shipment_payload(org_a, pieces=11)},
        format="json",
    )
    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["status"] == "CONFIRMED" and body["reviewed_by_name"]
    shipment = Shipment.objects.get(pk=body["shipment"]["id"])
    assert (shipment.pieces, str(shipment.weight_kg)) == (11, "1250.500")  # the person's value wins
    assert body["confirmed_data"]["pieces"] == "11"
    again = manager.post(
        reverse("document-confirm", args=[document.pk]),
        {"doc_type": "INVOICE", "action": "create", "shipment": shipment_payload(org_a)},
        format="json",
    )
    assert again.json()["error"]["reason"] == "not_reviewable"
    assert Shipment.objects.count() == 1


def test_confirm_validates_shipment_data(manager, org_a):
    document = processed(manager)
    response = manager.post(
        reverse("document-confirm", args=[document.pk]),
        {"doc_type": "INVOICE", "action": "create", "shipment": shipment_payload(org_a, weight_kg="-1")},
        format="json",
    )
    assert response.status_code == 400
    assert "weight_kg" in response.json()["error"]["details"]["shipment"]
    assert not Shipment.objects.exists()


def test_attach_to_existing_shipment_only_within_company(manager, org_a, org_b):
    document = processed(manager)
    foreign = make_shipment(org_b)
    url = reverse("document-confirm", args=[document.pk])
    assert manager.post(url, {"doc_type": "CMR", "action": "attach", "shipment_id": foreign.pk}).status_code == 404
    own = make_shipment(org_a)
    body = manager.post(url, {"doc_type": "CMR", "action": "attach", "shipment_id": own.pk}).json()
    assert body["shipment"]["id"] == own.pk and body["doc_type"] == "CMR"


def test_reject_requires_reason(manager):
    document = processed(manager)
    url = reverse("document-reject", args=[document.pk])
    assert manager.post(url, {"comment": ""}).status_code == 400
    assert manager.post(url, {"comment": "Не наш документ"}).json()["status"] == "REJECTED"


def test_company_b_cannot_see_or_touch_company_a_documents(manager, client_for, org_b, member):
    document = processed(manager)
    client_b = client_for(member(org_b, Role.OWNER).user)
    assert client_b.get(reverse("document-list")).json()["count"] == 0
    for name in ("document-detail", "document-file"):
        assert client_b.get(reverse(name, args=[document.pk])).status_code == 404
    for name in ("document-confirm", "document-reject", "document-reprocess"):
        assert client_b.post(reverse(name, args=[document.pk]), {}).status_code == 404
    assert client_b.delete(reverse("document-detail", args=[document.pk])).status_code == 404


def test_roles(client_for, org_a, member):
    keeper = client_for(member(org_a, Role.WAREHOUSE).user)
    assert keeper.get(reverse("document-list")).status_code == 403
    dispatcher = client_for(member(org_a, Role.DISPATCHER).user)
    document = uploaded(dispatcher)
    services.process_document(document.pk)
    assert dispatcher.post(reverse("document-reject", args=[document.pk]), {"comment": "x"}).status_code == 403
    assert dispatcher.delete(reverse("document-detail", args=[document.pk])).status_code == 403


def test_detail_has_pages_fields_link_and_duplicate(manager):
    data = text_pdf()
    first = processed(manager, data)
    second = uploaded(manager, data)  # same bytes
    body = manager.get(reverse("document-detail", args=[second.pk])).json()
    assert body["duplicate_of"] == first.pk
    detail = manager.get(reverse("document-detail", args=[first.pk])).json()
    assert detail["pages"][0]["preview_url"]
    assert {f["name"] for f in detail["extracted_fields"]} >= {"gross_weight_kg", "pieces", "sender_name"}
    link = manager.get(reverse("document-file", args=[first.pk])).json()
    assert link["url"] and link["expires_in"] > 0


def test_confirmed_document_cannot_be_deleted(manager, org_a):
    document = processed(manager)
    manager.post(
        reverse("document-confirm", args=[document.pk]),
        {"doc_type": "INVOICE", "action": "create", "shipment": shipment_payload(org_a)},
        format="json",
    )
    assert manager.delete(reverse("document-detail", args=[document.pk])).json()["error"]["reason"] == "document_locked"
    other = processed(manager)
    assert manager.delete(reverse("document-detail", args=[other.pk])).status_code == 204
