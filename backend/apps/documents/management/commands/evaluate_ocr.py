"""Measure OCR quality on REAL documents with hand-typed ground truth (CLAUDE.md rule 11).

Dataset layout: <dir>/<name>.pdf|.jpg|.png and <name>.txt with the exact text typed by a person.
Run inside the ocr-worker container:  python manage.py evaluate_ocr /data/ocr-eval
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ml import pipeline
from ml.engine import default_engine
from ml.metrics import cer, wer

TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


class Command(BaseCommand):
    help = "CER/WER of the document pipeline on a folder of real documents with ground-truth .txt files"

    def add_arguments(self, parser):
        parser.add_argument("directory")
        parser.add_argument("--json", action="store_true", help="print per-file results as JSON")

    def handle(self, directory, **options):
        root = Path(directory)
        samples = [p for p in sorted(root.iterdir()) if p.suffix.lower() in TYPES and p.with_suffix(".txt").exists()]
        if not samples:
            raise CommandError("Нет пар <файл> + <файл>.txt с эталонным текстом.")
        rows = []
        for path in samples:
            output = pipeline.process(
                path.read_bytes(),
                TYPES[path.suffix.lower()],
                engine_factory=lambda: default_engine(settings.OCR_LANG),
                max_pages=settings.MAX_DOCUMENT_PAGES,
                dpi=settings.OCR_DPI,
            )
            truth = path.with_suffix(".txt").read_text(encoding="utf-8")
            text = output.result.text
            rows.append(
                {
                    "file": path.name,
                    "engine": output.result.engine,
                    "cer": round(cer(truth, text), 4),
                    "wer": round(wer(truth, text), 4),
                }
            )
        if options["json"]:
            self.stdout.write(json.dumps(rows, ensure_ascii=False, indent=2))
        for row in rows:
            self.stdout.write(f"{row['file']:40} {row['engine']:10} CER {row['cer']:.3f}  WER {row['wer']:.3f}")
        n = len(rows)
        self.stdout.write(
            f"\n{n} документов · средний CER {sum(r['cer'] for r in rows) / n:.3f} · "
            f"средний WER {sum(r['wer'] for r in rows) / n:.3f}"
        )
