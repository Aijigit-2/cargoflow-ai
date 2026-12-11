import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { Card } from '@/components/ui/Card'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { Pagination } from '@/components/ui/Pagination'
import { Spinner } from '@/components/ui/Spinner'
import { api } from '@/services/api'
import { call } from '@/services/http'
import type { Paginated } from '@/types/api'
import { type AuditEntry, auditActions } from '@/types/audit'
import { formatDateTime } from '@/utils/format'

const PAGE_SIZE = 50

function details(data: Record<string, unknown>): string {
  return Object.entries(data)
    .map(([k, v]) => `${k}: ${String(v)}`)
    .join(', ')
}

/** Owner-only, read-only log of sensitive actions (who changed access, deleted, exported, paid). */
export function AuditPage() {
  const [action, setAction] = useState('')
  const [page, setPage] = useState(1)
  const log = useQuery({
    queryKey: ['audit', action, page],
    queryFn: () =>
      call(api.get<Paginated<AuditEntry>>('/audit/', { params: { page, page_size: PAGE_SIZE, ...(action ? { action } : {}) } })),
  })

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Журнал действий</h1>
        <select
          aria-label="Действие"
          value={action}
          onChange={(e) => {
            setAction(e.target.value)
            setPage(1)
          }}
          className="rounded-md border border-border bg-surface px-3 py-2 text-sm"
        >
          <option value="">Все действия</option>
          {Object.entries(auditActions).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </header>
      <Card>
        {log.isPending ? (
          <Spinner />
        ) : log.isError ? (
          <ErrorState message={log.error.message} onRetry={() => void log.refetch()} />
        ) : log.data.results.length === 0 ? (
          <EmptyState title="Записей нет" description="Здесь появятся изменения доступа, удаления, выгрузки и оплаты." />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-muted">
                  <tr>
                    <th className="py-2 pr-4 font-medium">Когда</th>
                    <th className="py-2 pr-4 font-medium">Кто</th>
                    <th className="py-2 pr-4 font-medium">Действие</th>
                    <th className="py-2 pr-4 font-medium">Объект</th>
                    <th className="py-2 font-medium">Подробности</th>
                  </tr>
                </thead>
                <tbody>
                  {log.data.results.map((e) => (
                    <tr key={e.id} className="border-t border-border align-top">
                      <td className="whitespace-nowrap py-2 pr-4 tabular-nums">{formatDateTime(e.created_at)}</td>
                      <td className="py-2 pr-4">{e.actor_email || 'Администратор платформы'}</td>
                      <td className="py-2 pr-4">{e.action_label}</td>
                      <td className="py-2 pr-4">{e.target_label || '—'}</td>
                      <td className="py-2 text-muted">{details(e.data) || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} count={log.data.count} onPageChange={setPage} />
          </>
        )}
      </Card>
    </div>
  )
}
