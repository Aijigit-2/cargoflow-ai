import { useState } from 'react'
import { Link } from 'react-router'

import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { Pagination } from '@/components/ui/Pagination'
import { Spinner } from '@/components/ui/Spinner'
import { formatDate, formatMoney, formatNumber } from '@/utils/format'

import { type ShipmentQuery, useShipments } from './api'
import { ShipmentStatusBadge } from './ShipmentStatusBadge'

interface ShipmentTableProps {
  query: ShipmentQuery
  emptyText: string
  /** Controlled page (e.g. from the URL); if omitted the table keeps its own page state. */
  page?: number
  onPageChange?: (page: number) => void
}

export function ShipmentTable({ query, emptyText, page: controlledPage, onPageChange }: ShipmentTableProps) {
  const [localPage, setLocalPage] = useState(1)
  const page = controlledPage ?? localPage
  const pageSize = query.page_size ?? 25
  const shipments = useShipments({ ...query, page, page_size: pageSize })

  if (shipments.isPending) return <Spinner />
  if (shipments.isError) return <ErrorState message={shipments.error.message} onRetry={() => void shipments.refetch()} />
  if (shipments.data.count === 0) return <EmptyState title={emptyText} />

  const showPrice = shipments.data.results.some((s) => 'price' in s)
  return (
    <>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border text-muted">
            <tr>
              <th className="py-2 pr-4 font-medium">Груз</th>
              <th className="py-2 pr-4 font-medium">Клиент</th>
              <th className="py-2 pr-4 font-medium">Маршрут</th>
              <th className="py-2 pr-4 text-right font-medium">Вес, кг</th>
              <th className="py-2 pr-4 text-right font-medium">Мест</th>
              {showPrice && <th className="py-2 pr-4 text-right font-medium">Стоимость</th>}
              <th className="py-2 pr-4 font-medium">Статус</th>
              <th className="py-2 font-medium">Создан</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {shipments.data.results.map((s) => (
              <tr key={s.id} className="hover:bg-background">
                <td className="py-2.5 pr-4">
                  <Link to={`/shipments/${s.id}`} className="font-mono font-medium text-primary hover:text-primary-hover">
                    {s.tracking_number}
                  </Link>
                  <p className="max-w-56 truncate text-muted" title={s.description}>
                    {s.internal_number} · {s.description}
                  </p>
                </td>
                <td className="py-2.5 pr-4">{s.customer_name}</td>
                <td className="py-2.5 pr-4 whitespace-nowrap">
                  {s.origin_city} → {s.destination_city}
                </td>
                <td className="py-2.5 pr-4 text-right">{formatNumber(s.weight_kg)}</td>
                <td className="py-2.5 pr-4 text-right">{s.pieces}</td>
                {showPrice && <td className="py-2.5 pr-4 text-right whitespace-nowrap">{formatMoney(s.price, s.currency)}</td>}
                <td className="py-2.5 pr-4">
                  <ShipmentStatusBadge status={s.status} />
                </td>
                <td className="py-2.5 whitespace-nowrap text-muted">{formatDate(s.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pagination page={page} pageSize={pageSize} count={shipments.data.count} onPageChange={onPageChange ?? setLocalPage} />
    </>
  )
}
