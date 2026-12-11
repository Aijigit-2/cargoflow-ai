import type { DocumentPage, ExtractedField } from '@/types/documents'

/** Page previews with the source line of the highlighted field outlined (bbox is in page fractions). */
export function PageViewer({ pages, highlight }: { pages: DocumentPage[]; highlight: ExtractedField | null }) {
  if (pages.length === 0) return <p className="text-sm text-muted">Превью страниц появится после распознавания.</p>
  return (
    <div className="space-y-4">
      {pages.map((page) => (
        <figure key={page.number} className="space-y-1">
          <div className="relative overflow-hidden rounded-md border border-border bg-white">
            <img src={page.preview_url} alt={`Страница ${page.number}`} className="block w-full" />
            {highlight?.bbox && highlight.page === page.number && (
              <div
                data-testid="field-highlight"
                className="pointer-events-none absolute rounded-sm border-2 border-primary bg-primary/15"
                style={{
                  left: `${highlight.bbox[0] * 100}%`,
                  top: `${highlight.bbox[1] * 100}%`,
                  width: `${(highlight.bbox[2] - highlight.bbox[0]) * 100}%`,
                  height: `${(highlight.bbox[3] - highlight.bbox[1]) * 100}%`,
                }}
              />
            )}
          </div>
          <figcaption className="text-xs text-muted">
            Страница {page.number} · {page.source === 'pdf-text' ? 'текст из PDF' : `OCR: ${page.source}`}
          </figcaption>
        </figure>
      ))}
    </div>
  )
}
