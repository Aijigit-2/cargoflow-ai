import { ErrorState } from '@/components/ui/ErrorState'
import { Spinner } from '@/components/ui/Spinner'
import { formatDateTime, formatNumber } from '@/utils/format'

import { usePhotos, useWarehouseEvents } from './api'

export function WarehouseHistory({ shipmentId }: { shipmentId: number }) {
  const events = useWarehouseEvents(shipmentId)
  if (events.isPending) return <Spinner />
  if (events.isError) return <ErrorState message={events.error.message} onRetry={() => void events.refetch()} />
  if (events.data.length === 0) return <p className="text-sm text-muted">Складских операций ещё не было.</p>
  return (
    <ol className="space-y-3 text-sm">
      {events.data.map((e) => (
        <li key={e.id} className="border-l-2 border-border pl-3">
          <p className="font-medium">
            {e.type_label}
            {e.location_code && <span className="ml-2 font-mono text-muted">{e.location_code}</span>}
          </p>
          {(e.weight_kg || e.length_cm) && (
            <p className="text-muted">
              {e.weight_kg && `${formatNumber(e.weight_kg)} кг`}
              {e.length_cm && ` · ${formatNumber(e.length_cm, 1)}×${formatNumber(e.width_cm, 1)}×${formatNumber(e.height_cm, 1)} см`}
            </p>
          )}
          {e.comment && <p className={e.is_damaged ? 'text-danger' : ''}>{e.comment}</p>}
          <p className="text-xs text-muted">
            {formatDateTime(e.created_at)} · {e.user_name ?? 'система'}
          </p>
        </li>
      ))}
    </ol>
  )
}

export function PhotoGallery({ shipmentId }: { shipmentId: number }) {
  const photos = usePhotos(shipmentId)
  if (photos.isPending) return <Spinner />
  if (photos.isError) return <ErrorState message={photos.error.message} onRetry={() => void photos.refetch()} />
  if (photos.data.length === 0) return <p className="text-sm text-muted">Фото нет.</p>
  return (
    <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
      {photos.data.map((p) => (
        <li key={p.id} className="text-xs">
          <a href={p.url} target="_blank" rel="noreferrer noopener">
            <img src={p.url} alt={p.caption || 'Фото груза'} className="aspect-square w-full rounded-md border border-border object-cover" />
          </a>
          <p className="mt-1 truncate">{p.caption || '—'}</p>
          <p className="text-muted">{formatDateTime(p.created_at)}</p>
        </li>
      ))}
    </ul>
  )
}
