"""Unit tests of the rule-based document AI. Inputs are hand-written test strings, not an evaluation set."""

from ml.classify import classify
from ml.extract import extract_fields
from ml.metrics import cer, wer
from ml.types import TextLine

from .documents_helpers import INVOICE_LINES


def lines(texts, confidence=1.0):
    return [TextLine(t, confidence, (0, i / 20, 1, (i + 1) / 20), 1) for i, t in enumerate(texts)]


def fields(texts, confidence=1.0):
    return {f.name: f for f in extract_fields(lines(texts, confidence))}


def test_classification_by_titles():
    assert classify("\n".join(INVOICE_LINES)).doc_type == "INVOICE"
    assert classify("PACKING LIST\nCTNS  N.W.  G.W.").doc_type == "PACKING_LIST"
    assert classify("Международная товарно-транспортная накладная CMR").doc_type == "CMR"
    assert classify("ДЕКЛАРАЦИЯ НА ТОВАРЫ\nкод товара по ТН ВЭД").doc_type == "CUSTOMS_DECLARATION"
    unknown = classify("Договор аренды склада")
    assert (unknown.doc_type, unknown.confidence) == ("OTHER", 0.0)


def test_invoice_fields_and_confidence():
    found = fields(INVOICE_LINES, confidence=0.9)
    assert found["document_number"].value == "YW-2026/118"
    assert found["document_date"].value == "2026-12-05"
    assert found["sender_name"].value == "Yiwu Shoes Trading Co., Ltd"
    assert found["recipient_name"].value == "Эрлан Асанов, Бишкек"
    assert found["recipient_phone"].value == "+996555123456"
    assert found["pieces"].value == "12"
    assert found["gross_weight_kg"].value == "1250.5"
    assert (found["total_amount"].value, found["currency"].value) == ("8400.00", "USD")
    # confidence = OCR confidence × rule reliability; labelled rules are trusted more than generic ones
    assert found["gross_weight_kg"].confidence == round(0.9 * 0.9, 3)
    assert found["recipient_phone"].confidence < found["gross_weight_kg"].confidence
    assert found["gross_weight_kg"].evidence == "Gross weight: 1 250,5 kg"


def test_russian_labels_and_party_on_next_line():
    found = fields(
        ["Отправитель:", "ООО «Шёлковый путь»", "Вес брутто 340 кг", "Количество мест: 7", "Итого 1 500,00 сом"]
    )
    assert found["sender_name"].value == "ООО «Шёлковый путь»"
    assert found["gross_weight_kg"].value == "340"
    assert found["pieces"].value == "7"
    assert (found["total_amount"].value, found["currency"].value) == ("1500.00", "KGS")


def test_nothing_is_invented_when_text_has_no_fields():
    assert extract_fields(lines(["Добрый день", "Спасибо за сотрудничество"])) == []


def test_invalid_dates_are_ignored():
    assert "document_date" not in fields(["Date: 31.02.2026"])


def test_cer_and_wer():
    assert cer("ИНВОЙС 123", "ИНВОЙС 123") == 0
    assert cer("abcd", "abed") == 0.25
    assert wer("gross weight 12 kg", "gross weigth 12 kg") == 0.25
    assert cer("", "x") == 1.0


def test_evaluate_ocr_command_on_text_pdf(tmp_path, settings):
    """The evaluation command works end to end (here on a generated PDF — a smoke test, not a quality metric)."""
    from io import StringIO

    from django.core.management import call_command

    from .documents_helpers import text_pdf

    (tmp_path / "sample.pdf").write_bytes(text_pdf(["Packing list", "Gross weight 10 kg"]))
    (tmp_path / "sample.txt").write_text("Packing list\nGross weight 10 kg", encoding="utf-8")
    out = StringIO()
    call_command("evaluate_ocr", str(tmp_path), stdout=out)
    assert "CER 0.000" in out.getvalue()
