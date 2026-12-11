import { Plus } from 'lucide-react'
import { Link } from 'react-router'

import { Card } from '@/components/ui/Card'
import { SearchInput } from '@/components/ui/SearchInput'
import { useAuth } from '@/features/auth/AuthContext'
import { ShipmentTable } from '@/features/shipments/ShipmentTable'
import { useListParams } from '@/hooks/useListParams'
import { allStatuses, type ShipmentStatus, statusLabels } from '@/types/shipments'

const orderings = [
  { value: '-created_at', label: 'Сначала новые' },
  { value: 'created_at', label: 'Сначала старые' },
  { value: 'planned_delivery_date', label: 'По плановой дате доставки' },
  { value: '-weight_kg', label: 'Самые тяжёлые' },
]

export function ShipmentsPage() {
  const { membership } = useAuth()
  const canCreate = membership?.role === 'OWNER' || membership?.role === 'MANAGER'
  const list = useListParams()
  const statuses = list.getAll('status') as ShipmentStatus[]
  const ordering = list.get('ordering') ?? '-created_at'

  const toggleStatus = (status: ShipmentStatus) =>
    list.update({ status: statuses.includes(status) ? statuses.filter((s) => s !== status) : [...statuses, status] })

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Грузы</h1>
          <p className="mt-1 text-sm text-muted">Все грузы компании, их статусы и маршруты.</p>
        </div>
        {canCreate && (
          <Link
            to="/shipments/new"
            className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover"
          >
            <Plus className="size-4" aria-hidden /> Новый груз
          </Link>
        )}
      </header>

      <Card>
        <div className="flex flex-wrap items-center gap-3">
          <SearchInput
            value={list.search}
            onChange={(search) => list.update({ search })}
            placeholder="Трек-номер, получатель, телефон, клиент"
          />
          <select
            aria-label="Сортировка"
            value={ordering}
            onChange={(e) => list.update({ ordering: e.target.value })}
            className="rounded-md border border-border bg-surface px-3 py-2 text-sm"
          >
            {orderings.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Фильтр по статусу">
          {allStatuses.map((status) => {
            const active = statuses.includes(status)
            return (
              <button
                key={status}
                type="button"
                aria-pressed={active}
                onClick={() => toggleStatus(status)}
                className={`rounded-full border px-3 py-1 text-xs ${
                  active ? 'border-primary bg-primary/10 text-primary' : 'border-border text-muted hover:bg-background'
                }`}
              >
                {statusLabels[status]}
              </button>
            )
          })}
          {statuses.length > 0 && (
            <button type="button" onClick={() => list.update({ status: null })} className="px-2 text-xs text-primary">
              Сбросить
            </button>
          )}
        </div>
        <div className="mt-4">
          <ShipmentTable
            query={{ search: list.search, status: statuses, ordering }}
            page={list.page}
            onPageChange={(page) => list.update({ page: String(page) }, false)}
            emptyText={list.search || statuses.length ? 'Ничего не найдено' : 'Грузов пока нет'}
          />
        </div>
      </Card>
    </div>
  )
}
