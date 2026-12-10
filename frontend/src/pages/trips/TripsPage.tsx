import { Plus } from 'lucide-react'
import { Link } from 'react-router'

import { Card } from '@/components/ui/Card'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { Pagination } from '@/components/ui/Pagination'
import { SearchInput } from '@/components/ui/SearchInput'
import { Spinner } from '@/components/ui/Spinner'
import { useAuth } from '@/features/auth/AuthContext'
import { useTrips } from '@/features/trips/api'
import { TripStatusBadge } from '@/features/trips/TripStatusBadge'
import { useListParams } from '@/hooks/useListParams'
import { type TripStatus, tripStatusLabels } from '@/types/trips'
import { formatDateTime, formatNumber } from '@/utils/format'

const statuses = Object.keys(tripStatusLabels) as TripStatus[]

export function TripsPage() {
  const { membership } = useAuth()
  const canCreate = ['OWNER', 'MANAGER', 'DISPATCHER'].includes(membership?.role ?? '')
  const list = useListParams()
  const selected = list.getAll('status') as TripStatus[]
  const trips = useTrips({ search: list.search, status: selected, page: list.page })

  const toggle = (status: TripStatus) =>
    list.update({ status: selected.includes(status) ? selected.filter((s) => s !== status) : [...selected, status] })

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Рейсы</h1>
          <p className="mt-1 text-sm text-muted">Консолидация грузов в машину, отправка и прибытие.</p>
        </div>
        {canCreate && (
          <Link to="/trips/new" className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover">
            <Plus className="size-4" aria-hidden /> Новый рейс
          </Link>
        )}
      </header>
      <Card>
        <SearchInput value={list.search} onChange={(search) => list.update({ search })} placeholder="Номер рейса, госномер, водитель, город" />
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Фильтр по статусу">
          {statuses.map((status) => (
            <button
              key={status}
              type="button"
              aria-pressed={selected.includes(status)}
              onClick={() => toggle(status)}
              className={`rounded-full border px-3 py-1 text-xs ${
                selected.includes(status) ? 'border-primary bg-primary/10 text-primary' : 'border-border text-muted hover:bg-background'
              }`}
            >
              {tripStatusLabels[status]}
            </button>
          ))}
        </div>
        <div className="mt-4">
          {trips.isPending ? (
            <Spinner />
          ) : trips.isError ? (
            <ErrorState message={trips.error.message} onRetry={() => void trips.refetch()} />
          ) : trips.data.count === 0 ? (
            <EmptyState title={list.search || selected.length ? 'Ничего не найдено' : 'Рейсов пока нет'} />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-border text-muted">
                    <tr>
                      <th className="py-2 pr-4 font-medium">Рейс</th>
                      <th className="py-2 pr-4 font-medium">Маршрут</th>
                      <th className="py-2 pr-4 font-medium">Отправление</th>
                      <th className="py-2 pr-4 font-medium">Машина / водитель</th>
                      <th className="py-2 pr-4 text-right font-medium">Грузов</th>
                      <th className="py-2 pr-4 text-right font-medium">Вес, кг</th>
                      <th className="py-2 font-medium">Статус</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {trips.data.results.map((t) => (
                      <tr key={t.id}>
                        <td className="py-2 pr-4">
                          <Link to={`/trips/${t.id}`} className="font-mono font-medium text-primary hover:text-primary-hover">
                            {t.number}
                          </Link>
                        </td>
                        <td className="py-2 pr-4">
                          {t.origin_city} → {t.destination_city}
                        </td>
                        <td className="py-2 pr-4 whitespace-nowrap">{formatDateTime(t.departed_at ?? t.planned_departure_at)}</td>
                        <td className="py-2 pr-4">
                          {t.vehicle_number || '—'}
                          {t.driver_name && <span className="block text-xs text-muted">{t.driver_name}</span>}
                        </td>
                        <td className="py-2 pr-4 text-right">{t.shipments_count}</td>
                        <td className="py-2 pr-4 text-right">{formatNumber(t.total_weight_kg ?? 0)}</td>
                        <td className="py-2">
                          <TripStatusBadge status={t.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={list.page} pageSize={25} count={trips.data.count} onPageChange={(page) => list.update({ page: String(page) }, false)} />
            </>
          )}
        </div>
      </Card>
    </div>
  )
}
