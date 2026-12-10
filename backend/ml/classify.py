"""Rule-based document type classification (ADR 9).

Keywords are weighted: document titles are strong evidence, typical column names are weak. An ML classifier
can replace this only after there are enough REAL labelled documents to train and evaluate it honestly.
"""

import re
from dataclasses import dataclass

INVOICE, PACKING_LIST, CMR, CUSTOMS, OTHER = "INVOICE", "PACKING_LIST", "CMR", "CUSTOMS_DECLARATION", "OTHER"

RULES: dict[str, list[tuple[str, int]]] = {
    INVOICE: [
        (r"commercial\s+invoice", 5),
        (r"\binvoice\b", 3),
        (r"инвойс", 4),
        (r"сч[её]т[- ]фактура", 5),
        (r"proforma", 3),
        (r"unit\s+price|цена\s+за\s+ед", 1),
        (r"total\s+amount|итого\s+к\s+оплате", 1),
    ],
    PACKING_LIST: [
        (r"packing\s+list", 6),
        (r"упаковочный\s+лист|упаковочная\s+ведомость", 6),
        (r"\bctns?\b|cartons?", 1),
        (r"net\s+weight|нетто", 1),
        (r"gross\s+weight|брутто", 1),
    ],
    CMR: [
        (r"\bcmr\b", 6),
        (r"международная\s+товарно[- ]транспортная\s+накладная", 6),
        (r"lettre\s+de\s+voiture", 4),
        (r"перевозчик|carrier", 1),
        (r"грузоотправитель|грузополучатель", 1),
    ],
    CUSTOMS: [
        (r"декларация\s+на\s+товары", 6),
        (r"таможенная\s+декларация|customs\s+declaration", 6),
        (r"\bгтд\b", 4),
        (r"код\s+товара|тн\s*вэд|hs\s+code", 2),
    ],
}
MIN_SCORE = 3


@dataclass(frozen=True)
class Classification:
    doc_type: str
    confidence: float
    matched: tuple[str, ...]


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("ё", "е"))


def classify(text: str) -> Classification:
    normalized = normalize(text)
    scores: dict[str, int] = {}
    matched: dict[str, list[str]] = {}
    for doc_type, rules in RULES.items():
        for pattern, weight in rules:
            found = re.search(pattern, normalized)
            if found:
                scores[doc_type] = scores.get(doc_type, 0) + weight
                matched.setdefault(doc_type, []).append(found.group(0))
    if not scores:
        return Classification(OTHER, 0.0, ())
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    best, score = ranked[0]
    runner_up = ranked[1][1] if len(ranked) > 1 else 0
    if score < MIN_SCORE:
        return Classification(OTHER, 0.0, tuple(matched[best]))
    # Not a probability: a margin-based score for sorting and UI hints only.
    confidence = round(min(0.99, score / (score + runner_up + 2)), 2)
    return Classification(best, confidence, tuple(matched[best]))
