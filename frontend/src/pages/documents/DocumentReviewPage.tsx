import { ExternalLink, RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { ErrorState } from '@/components/ui/ErrorState'
import { TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { useAuth } from '@/features/auth/AuthContext'
import { openOriginal, useDocument, useDocumentAction } from '@/features/documents/api'
import { Confidence, DocumentStatusBadge } from '@/features/documents/DocumentStatusBadge'
import { PageViewer } from '@/features/documents/PageViewer'
import { ReviewForm } from '@/features/documents/ReviewForm'
import { type ExtractedField, fieldLabels } from '@/types/documents'
import { formatDateTime } from '@/utils/format'

export function DocumentReviewPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const { membership } = useAuth()
  const canReview = membership?.role === 'OWNER' || membership?.role === 'MANAGER'
  const doc = useDocument(id)
  const actions = useDocumentAction(id)
  const [highlight, setHighlight] = useState<ExtractedField | null>(null)
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (doc.isPending) return <Spinner />
  if (doc.isError) return <ErrorState message={doc.error.message} onRetry={() => void doc.refetch()} />
  const d = doc.data
  const busy = d.status === 'QUEUED' || d.status === 'PROCESSING'

  const run = (promise: Promise<unknown>) => promise.catch((e: unknown) => setError(e instanceof Error ? e.message : 'Ошибка'))

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link to="/documents" className="text-sm text-muted hover:text-text">
            ← Документы
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-semibold break-all">{d.original_name}</h1>
            <DocumentStatusBadge status={d.status} />
          </div>
          <p className="text-sm text-muted">
            {busy ? 'Распознаётся…' : `${d.doc_type_label}`} · загружен {formatDateTime(d.created_at)}
            {d.uploaded_by_name && ` · ${d.uploaded_by_name}`}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => void run(openOriginal(d.id))}>
            <ExternalLink className="size-4" aria-hidden /> Оригинал
          </Button>
          {(d.status === 'FAILED' || d.status === 'NEEDS_REVIEW') && (
            <Button variant="secondary" loading={actions.reprocess.isPending} onClick={() => void run(actions.reprocess.mutateAsync())}>
              <RotateCcw className="size-4" aria-hidden /> Распознать заново
            </Button>
          )}
          {canReview && d.status !== 'CONFIRMED' && !busy && (
            <Button variant="ghost" onClick={() => setConfirmDelete(true)}>
              Удалить
            </Button>
          )}
        </div>
      </header>
      <FormAlert message={error} />
      {d.status === 'FAILED' && <FormAlert message={d.error} />}
      {d.duplicate_of && (
        <FormAlert tone="error" message={`Такой же файл уже загружен: документ №${d.duplicate_of}.`} />
      )}

      <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
        <Card title="Страницы">
          {busy ? <Spinner /> : <PageViewer pages={d.pages} highlight={highlight} />}
        </Card>
        <div className="space-y-6">
          <Card title="Найдено в документе">
            {d.extracted_fields.length === 0 ? (
              <p className="text-sm text-muted">{busy ? 'Ждём распознавания…' : 'Поля не найдены — заполните данные вручную.'}</p>
            ) : (
              <ul className="divide-y divide-border text-sm">
                {d.extracted_fields.map((f) => (
                  <li key={f.name}>
                    <button
                      type="button"
                      onMouseEnter={() => setHighlight(f)}
                      onFocus={() => setHighlight(f)}
                      onClick={() => setHighlight(f)}
                      className="flex w-full items-baseline justify-between gap-3 py-2 text-left hover:bg-background"
                    >
                      <span className="text-muted">{fieldLabels[f.name] ?? f.name}</span>
                      <span className="text-right">
                        <span className="font-medium">{f.value}</span> <Confidence value={f.confidence} />
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {d.ocr && (
              <p className="mt-3 text-xs text-muted">
                {d.ocr.engine === 'pdf-text' ? 'Текст взят из PDF без OCR' : `OCR: ${d.ocr.engine_version}`} · {d.ocr.duration_ms} мс
                {d.ocr.mean_confidence !== null && ` · средняя уверенность ${Math.round(d.ocr.mean_confidence * 100)}%`}
              </p>
            )}
          </Card>

          {d.status === 'NEEDS_REVIEW' && canReview && (
            <Card title="Проверка">
              <ReviewForm doc={d} onFocusField={setHighlight} />
              <div className="mt-4 border-t border-border pt-4">
                <Button variant="ghost" onClick={() => setRejecting(true)}>
                  Отклонить документ
                </Button>
              </div>
            </Card>
          )}
          {d.status === 'NEEDS_REVIEW' && !canReview && (
            <Card>
              <p className="text-sm text-muted">Проверку подтверждает владелец или менеджер.</p>
            </Card>
          )}
          {(d.status === 'CONFIRMED' || d.status === 'REJECTED') && (
            <Card title="Результат проверки">
              <p className="text-sm">
                {d.status === 'CONFIRMED' ? 'Подтверждён' : 'Отклонён'} · {d.reviewed_by_name} · {formatDateTime(d.reviewed_at)}
              </p>
              {d.shipment && (
                <p className="mt-1 text-sm">
                  Груз:{' '}
                  <Link to={`/shipments/${d.shipment.id}`} className="font-mono text-primary hover:text-primary-hover">
                    {d.shipment.internal_number}
                  </Link>
                </p>
              )}
              {d.review_comment && <p className="mt-1 text-sm text-muted">{d.review_comment}</p>}
            </Card>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={rejecting}
        title="Отклонить документ?"
        description="Укажите причину — она сохранится в истории."
        confirmLabel="Отклонить"
        loading={actions.reject.isPending}
        onCancel={() => setRejecting(false)}
        onConfirm={() => {
          if (!reason.trim()) return
          void run(actions.reject.mutateAsync(reason)).finally(() => setRejecting(false))
        }}
      >
        <TextField label="Причина" value={reason} onChange={(e) => setReason(e.target.value)} />
      </ConfirmDialog>
      <ConfirmDialog
        open={confirmDelete}
        title="Удалить документ?"
        description="Файл и результаты распознавания будут удалены."
        confirmLabel="Удалить"
        loading={actions.remove.isPending}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={() => void run(actions.remove.mutateAsync().then(() => navigate('/documents', { replace: true })))}
      />
    </div>
  )
}
