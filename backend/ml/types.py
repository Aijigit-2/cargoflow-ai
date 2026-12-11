from dataclasses import dataclass, field

BBox = tuple[float, float, float, float]  # x0, y0, x1, y1 as fractions of the page size (0..1)


@dataclass(frozen=True)
class TextLine:
    text: str
    confidence: float  # 0..1; text taken from a PDF text layer is exact → 1.0
    bbox: BBox
    page: int  # 1-based


@dataclass
class PageText:
    number: int
    width: int
    height: int
    source: str  # "pdf-text" or the OCR engine name
    lines: list[TextLine] = field(default_factory=list)


@dataclass
class ExtractionResult:
    pages: list[PageText]
    engine: str
    engine_version: str

    @property
    def lines(self) -> list[TextLine]:
        return [line for page in self.pages for line in page.lines]

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)

    @property
    def mean_confidence(self) -> float | None:
        lines = self.lines
        if not lines:
            return None
        return round(sum(line.confidence for line in lines) / len(lines), 4)


@dataclass(frozen=True)
class Field:
    """A value found in the document. The user must confirm it before anything is created."""

    name: str
    value: str
    confidence: float
    page: int | None = None
    bbox: BBox | None = None
    evidence: str = ""  # the source line, shown to the reviewer
