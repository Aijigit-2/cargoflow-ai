"""Rule-based field extraction from text lines. Every value is a SUGGESTION for a human reviewer.

Confidence = OCR confidence of the source line × reliability of the rule that matched it.
"""

import re
from collections.abc import Iterable
from datetime import date

from .classify import normalize
from .types import Field, TextLine

LABELLED, GENERIC = 0.9, 0.6

NUMBER = r"(\d{1,3}(?:[  ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"
CURRENCIES = {
    "usd": "USD", "$": "USD", "долл": "USD", "cny": "CNY", "rmb": "CNY", "¥": "CNY", "юан": "CNY",
    "kgs": "KGS", "сом": "KGS", "kzt": "KZT", "₸": "KZT", "тенге": "KZT", "uzs": "UZS", "сум": "UZS",
}  # fmt: skip

PATTERNS = {
    "document_number": [
        (
            r"(?:invoice|инвойс|сч[её]т(?:[- ]фактура)?|cmr|накладная|packing list|упаковочный лист)"
            r"\s*(?:no\.?|number|№|#)\s*[:.]?\s*"
            r"([a-zа-я0-9][a-zа-я0-9\-/]{1,30})",
            LABELLED,
        ),
        (r"(?:^|\s)(?:№|no\.)\s*([a-zа-я0-9][a-zа-я0-9\-/]{1,30})", GENERIC),
    ],
    "gross_weight_kg": [
        (rf"(?:gross\s*weight|g\.\s*w\.|вес\s*брутто|брутто)[^\d]{{0,15}}{NUMBER}\s*(?:kgs?|кг)?", LABELLED),
        (rf"(?:weight|вес)[^\d]{{0,15}}{NUMBER}\s*(?:kgs?|кг)", LABELLED),
        (rf"{NUMBER}\s*(?:kgs?|кг)\b", GENERIC),
    ],
    "pieces": [
        (
            r"(?:total\s*(?:packages|ctns|cartons)|кол-?во\s*мест|количество\s*мест|число\s*мест)[^\d]{0,10}(\d{1,5})",
            LABELLED,
        ),
        (r"(\d{1,5})\s*(?:мест[ао]?|ctns?|cartons?|packages|pkgs|короб\w*|мешк\w*|паллет\w*)\b", GENERIC),
    ],
    "total_amount": [
        (
            rf"(?:total\s*amount|grand\s*total|amount\s*due|итого(?:\s*к\s*оплате)?|сумма)[^\d]{{0,20}}{NUMBER}",
            LABELLED,
        ),
        (rf"\btotal\b(?!\s*(?:packages|ctns|cartons|weight|pcs|qty|quantity|net|gross))[^\d]{{0,20}}{NUMBER}", GENERIC),
    ],
}
PARTY_LABELS = {
    "sender_name": r"(?:shipper|exporter|seller|consignor|sender|грузоотправитель|отправитель|продавец)",
    "recipient_name": r"(?:consignee|buyer|importer|receiver|грузополучатель|получатель|покупатель)",
}
DATE_RE = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b|\b(\d{4})-(\d{2})-(\d{2})\b")
PHONE_RE = re.compile(r"(\+?(?:996|998|7|86)[\d\s()\-]{8,16}\d)")


def to_decimal_text(raw: str) -> str:
    return raw.replace(" ", "").replace(" ", "").replace(",", ".")


def _field(name, value, line: TextLine, weight) -> Field:
    return Field(name, value, round(line.confidence * weight, 3), line.page, line.bbox, line.text)


def _best(candidates: Iterable[Field]) -> Field | None:
    return max(candidates, key=lambda f: f.confidence, default=None)


def _regex_fields(lines: list[TextLine]) -> list[Field]:
    found = []
    for name, rules in PATTERNS.items():
        candidates = []
        for line in lines:
            text = normalize(line.text)
            for pattern, weight in rules:
                match = re.search(pattern, text)
                if match:
                    value = match.group(1)
                    if name in ("gross_weight_kg", "total_amount"):
                        value = to_decimal_text(value)
                    elif name == "document_number":
                        value = _original_case(line.text, value)
                    candidates.append(_field(name, value, line, weight))
                    break
        if best := _best(candidates):
            found.append(best)
            if name == "total_amount":
                currency = _currency(best.evidence)
                if currency:
                    found.append(Field("currency", currency, best.confidence, best.page, best.bbox, best.evidence))
    return found


def _original_case(source: str, lowered: str) -> str:
    index = source.lower().find(lowered)
    return source[index : index + len(lowered)] if index >= 0 else lowered.upper()


def _currency(text: str) -> str | None:
    lowered = normalize(text)
    for marker, code in CURRENCIES.items():
        if marker in lowered:
            return code
    return None


def _date(lines: list[TextLine]) -> Field | None:
    candidates = []
    for line in lines:
        for match in DATE_RE.finditer(line.text):
            d, m, y, iy, im, iday = match.groups()
            try:
                value = date(int(y), int(m), int(d)) if y else date(int(iy), int(im), int(iday))
            except ValueError:
                continue
            labelled = re.search(r"date|дата|от\s", normalize(line.text))
            candidates.append(_field("document_date", value.isoformat(), line, LABELLED if labelled else GENERIC))
    return _best(candidates)


def _parties(lines: list[TextLine]) -> list[Field]:
    """'Shipper: Yiwu Shoes Co' or a label line followed by the name on the next line."""
    found = []
    for name, label in PARTY_LABELS.items():
        for index, line in enumerate(lines):
            match = re.match(rf"\s*\d*\.?\s*{label}\b\s*[:\-]?\s*(.*)$", line.text, flags=re.IGNORECASE)
            if not match:
                continue
            value = _strip_phone(match.group(1))
            source = line
            if len(value) < 3 and index + 1 < len(lines):
                source = lines[index + 1]
                value = _strip_phone(source.text)
            if len(value) >= 3:
                found.append(_field(name, value[:200], source, LABELLED))
                break
    return found


def _strip_phone(text: str) -> str:
    return PHONE_RE.sub("", text).strip(" :;,")


def _phone(lines: list[TextLine]) -> Field | None:
    for line in lines:
        match = PHONE_RE.search(line.text)
        if match:
            digits = re.sub(r"[^\d+]", "", match.group(1))
            return _field("recipient_phone", digits if digits.startswith("+") else f"+{digits}", line, GENERIC)
    return None


def extract_fields(lines: list[TextLine]) -> list[Field]:
    fields = _regex_fields(lines) + _parties(lines)
    for extra in (_date(lines), _phone(lines)):
        if extra:
            fields.append(extra)
    return fields
