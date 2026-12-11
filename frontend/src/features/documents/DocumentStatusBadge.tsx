import { type DocumentStatus, documentStatusLabels } from '@/types/documents'

const tone: Record<DocumentStatus, string> = {
  QUEUED: 'bg-muted/10 text-muted',
  PROCESSING: 'bg-primary/10 text-primary animate-pulse',
  NEEDS_REVIEW: 'bg-warning/10 text-warning',
  CONFIRMED: 'bg-success/10 text-success',
  REJECTED: 'bg-muted/10 text-muted line-through',
  FAILED: 'bg-danger/10 text-danger',
}

export function DocumentStatusBadge({ status }: { status: DocumentStatus }) {
  return (
    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${tone[status]}`}>
      {documentStatusLabels[status]}
    </span>
  )
}

/** Confidence as a small coloured percentage: below 70% the reviewer should look closely. */
export function Confidence({ value }: { value: number | null | undefined }) {
  if (value === null || value === undefined) return null
  const percent = Math.round(value * 100)
  const color = value >= 0.85 ? 'text-success' : value >= 0.7 ? 'text-warning' : 'text-danger'
  return <span className={`text-xs font-medium ${color}`} title="Уверенность распознавания">{percent}%</span>
}
