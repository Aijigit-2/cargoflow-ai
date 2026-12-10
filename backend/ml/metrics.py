"""OCR quality metrics. Report them ONLY on real documents with hand-made ground truth (CLAUDE.md rule 11)."""


def _levenshtein(a: list, b: list) -> int:
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def _clean(text: str) -> str:
    return " ".join(text.split())


def cer(reference: str, hypothesis: str) -> float:
    """Character error rate: edit distance / reference length."""
    ref, hyp = _clean(reference), _clean(hypothesis)
    return _levenshtein(list(ref), list(hyp)) / max(1, len(ref))


def wer(reference: str, hypothesis: str) -> float:
    ref, hyp = _clean(reference).split(), _clean(hypothesis).split()
    return _levenshtein(ref, hyp) / max(1, len(ref))
