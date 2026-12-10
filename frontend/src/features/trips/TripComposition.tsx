import { X } from 'lucide-react'
import { Link } from 'react-router'

import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { ShipmentStatusBadge } from '@/features/shipments/ShipmentStatusBadge'
import { formatNumber } from '@/utils/format'

import { useRemoveFromTrip, useTripItems } from './api'

export function TripComposition({ tripId, canEdit }: { tripId: number; canEdit: boolean }) {
  const items = useTripItems(tripId)
  const remove = useRemoveFromTrip(tripId)

  if (items.isPending) return <Spinner />
  if (items.isError) return <ErrorState message={items.error.message} onRetry={() => void items.refetch()} />
  if (items.data.length === 0) return <EmptyState title="В рейсе пока нет грузов" />

  return (
    <div className="space-y-3">
      {remove.isError && <FormAlert message={remove.error.message} />}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border text-muted">
            <tr>
              <th className="py-2 pr-4 font-medium">Груз</th>
              <th className="py-2 pr-4 font-medium">Описание</th>
              <th className="py-2 pr-4 font-medium">Куда</th>
              <th className="py-2 pr-4 text-right font-medium">Вес, кг</th>
              <th className="py-2 pr-4 text-right font-medium">Объём, м³</th>
              <th className="py-2 pr-4 text-right font-medium">Мест</th>
              <th className="py-2 pr-4 font-medium">Статус</th>
              {canEdit && <th aria-label="Действия" />}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {items.data.map(({ id, shipment: s }) => (
              <tr key={id}>
                <td className="py-2 pr-4">
                  <Link to={`/shipments/${s.id}`} className="font-mono text-primary hover:text-primary-hover">
                    {s.tracking_number}
                  </Link>
                  <span className="block text-xs text-muted">{s.customer_name}</span>
                </td>
                <td className="py-2 pr-4">{s.description}</td>
                <td className="py-2 pr-4">{s.destination_city}</td>
                <td className="py-2 pr-4 text-right">{formatNumber(s.weight_kg)}</td>
                <td className="py-2 pr-4 text-right">{formatNumber(s.volume_m3)}</td>
                <td className="py-2 pr-4 text-right">{s.pieces}</td>
                <td className="py-2 pr-4">
                  <ShipmentStatusBadge status={s.status} />
                </td>
                {canEdit && (
                  <td className="py-2 text-right">
                    <button
                      type="button"
                      aria-label={`Снять ${s.tracking_number} с рейса`}
                      disabled={remove.isPending}
                      onClick={() => remove.mutate(s.id)}
                      className="p-1 text-muted hover:text-danger"
                    >
                      <X className="size-4" aria-hidden />
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
