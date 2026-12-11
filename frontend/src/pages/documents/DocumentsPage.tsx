import { Link } from 'react-router'

import { Card } from '@/components/ui/Card'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { Pagination } from '@/components/ui/Pagination'
import { SearchInput } from '@/components/ui/SearchInput'
import { Spinner } from '@/components/ui/Spinner'
import { useDocuments } from '@/features/documents/api'
import { Confidence, DocumentStatusBadge } from '@/features/documents/DocumentStatusBadge'
import { UploadZone } from '@/features/documents/UploadZone'
import { useListParams } from '@/hooks/useListParams'
import { type DocumentStatus, documentStatusLabels } from '@/types/documents'
import { formatDateTime } from '@/utils/format'

const statuses = Object.keys(documentStatusLabels) as DocumentStatus[]

export function DocumentsPage() {
  const list = useListParams()
  const selected = list.getAll('status') as DocumentStatus[]
  const documents = useDocuments({ search: list.search, status: selected, page: list.page })
  const toggle = (s: DocumentStatus) =>
    list.update({ status: selected.includes(s) ? selected.filter((x) => x !== s) : [...selected, s] })

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Документы</h1>
        <p className="mt-1 text-sm text-muted">
          Система распознаёт текст и предлагает данные груза. Груз создаётся только после вашей проверки.
        </p>
      </header>
      <Card>
        <UploadZone />
      </Card>
      <Card>
        <SearchInput value={list.search} onChange={(search) => list.update({ search })} placeholder="Имя файла, номер груза" />
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Фильтр по статусу">
          {statuses.map((s) => (
            <button
              key={s}
              type="button"
              aria-pressed={selected.includes(s)}
              onClick={() => toggle(s)}
              className={`rounded-full border px-3 py-1 text-xs ${
                selected.includes(s) ? 'border-primary bg-primary/10 text-primary' : 'border-border text-muted hover:bg-background'
              }`}
            >
              {documentStatusLabels[s]}
            </button>
          ))}
        </div>
        <div className="mt-4">
          {documents.isPending ? (
            <Spinner />
          ) : documents.isError ? (
            <ErrorState message={documents.error.message} onRetry={() => void documents.refetch()} />
          ) : documents.data.count === 0 ? (
            <EmptyState title={list.search || selected.length ? 'Ничего не найдено' : 'Документов пока нет'} />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-border text-muted">
                    <tr>
                      <th className="py-2 pr-4 font-medium">Файл</th>
                      <th className="py-2 pr-4 font-medium">Тип</th>
                      <th className="py-2 pr-4 font-medium">Статус</th>
                      <th className="py-2 pr-4 font-medium">Груз</th>
                      <th className="py-2 font-medium">Загружен</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {documents.data.results.map((d) => (
                      <tr key={d.id}>
                        <td className="py-2 pr-4">
                          <Link to={`/documents/${d.id}`} className="font-medium text-primary hover:text-primary-hover">
                            {d.original_name}
                          </Link>
                          {d.page_count && <span className="block text-xs text-muted">{d.page_count} стр.</span>}
                        </td>
                        <td className="py-2 pr-4">
                          {d.status === 'QUEUED' || d.status === 'PROCESSING' ? '—' : d.doc_type_label}{' '}
                          {d.status === 'NEEDS_REVIEW' && <Confidence value={d.doc_type_confidence} />}
                        </td>
                        <td className="py-2 pr-4">
                          <DocumentStatusBadge status={d.status} />
                          {d.status === 'FAILED' && <span className="mt-0.5 block max-w-xs text-xs text-danger">{d.error}</span>}
                        </td>
                        <td className="py-2 pr-4">
                          {d.shipment ? (
                            <Link to={`/shipments/${d.shipment.id}`} className="font-mono text-primary hover:text-primary-hover">
                              {d.shipment.internal_number}
                            </Link>
                          ) : (
                            '—'
                          )}
                        </td>
                        <td className="py-2 whitespace-nowrap text-muted">
                          {formatDateTime(d.created_at)}
                          {d.uploaded_by_name && <span className="block text-xs">{d.uploaded_by_name}</span>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={list.page} pageSize={25} count={documents.data.count} onPageChange={(page) => list.update({ page: String(page) }, false)} />
            </>
          )}
        </div>
      </Card>
    </div>
  )
}
