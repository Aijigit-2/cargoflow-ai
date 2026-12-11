import { Link } from 'react-router'

import { Card } from '@/components/ui/Card'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { Pagination } from '@/components/ui/Pagination'
import { SearchInput } from '@/components/ui/SearchInput'
import { Spinner } from '@/components/ui/Spinner'
import { usePortalShipments } from '@/features/portal/api'
import { ShipmentStatusBadge } from '@/features/shipments/ShipmentStatusBadge'
import { useListParams } from '@/hooks/useListParams'
import { allStatuses, type ShipmentStatus, statusLabels } from '@/types/shipments'
import { formatDate, formatNumber } from '@/utils/format'

const PAGE_SIZE = 20

export function PortalShipmentsPage() {
  const list = useListParams()
  const status = (list.get('status') ?? '') as ShipmentStatus | ''
  const shipments = usePortalShipments({ search: list.search, status: status || undefined, page: list.page })

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Мои грузы</h1>
        <p className="mt-1 text-sm text-muted">Статусы обновляются компанией на каждом этапе перевозки.</p>
      </header>
      <Card>
        <div className="flex flex-wrap items-center gap-3">
          <SearchInput value={list.search} onChange={(search) => list.update({ search })} placeholder="Трек-номер, описание, город" />
          <select
            aria-label="Статус"
            value={status}
            onChange={(e) => list.update({ status: e.target.value || null })}
            className="rounded-md border border-border bg-surface px-3 py-2 text-sm"
          >
            <option value="">Все статусы</option>
            {allStatuses.map((s) => (
              <option key={s} value={s}>
                {statusLabels[s]}
              </option>
            ))}
          </select>
        </div>
        <div className="mt-4">
          {shipments.isPending ? (
            <Spinner />
          ) : shipments.isError ? (
            <ErrorState message={shipments.error.message} onRetry={() => void shipments.refetch()} />
          ) : shipments.data.count === 0 ? (
            <EmptyState
              title={list.search || status ? 'Ничего не найдено' : 'Грузов пока нет'}
              description={list.search || status ? 'Измените поиск или фильтр.' : 'Когда компания оформит ваш груз, он появится здесь.'}
            />
          ) : (
            <>
              <ul className="divide-y divide-border">
                {shipments.data.results.map((s) => (
                  <li key={s.tracking_number}>
                    <Link
                      to={`/portal/shipments/${s.tracking_number}`}
                      className="flex flex-wrap items-center justify-between gap-3 py-3 hover:bg-background"
                    >
                      <div className="min-w-0">
                        <p className="font-mono text-sm font-medium text-primary">{s.tracking_number}</p>
                        <p className="truncate text-sm">{s.description}</p>
                        <p className="text-xs text-muted">
                          {s.origin_city} → {s.destination_city} · {s.pieces} мест · {formatNumber(s.weight_kg)} кг
                        </p>
                      </div>
                      <div className="text-right">
                        <ShipmentStatusBadge status={s.status} />
                        <p className="mt-1 text-xs text-muted">план: {formatDate(s.planned_delivery_date)}</p>
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
              <Pagination
                page={list.page}
                pageSize={PAGE_SIZE}
                count={shipments.data.count}
                onPageChange={(page) => list.update({ page: String(page) }, false)}
              />
            </>
          )}
        </div>
      </Card>
    </div>
  )
}
