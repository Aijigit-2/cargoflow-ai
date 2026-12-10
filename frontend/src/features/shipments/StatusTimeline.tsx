import { ErrorState } from '@/components/ui/ErrorState'
import { Spinner } from '@/components/ui/Spinner'
import { formatDateTime } from '@/utils/format'

import { useShipmentHistory } from './api'
import { ShipmentStatusBadge } from './ShipmentStatusBadge'

export function StatusTimeline({ shipmentId }: { shipmentId: number }) {
  const history = useShipmentHistory(shipmentId)
  if (history.isPending) return <Spinner />
  if (history.isError) return <ErrorState message={history.error.message} onRetry={() => void history.refetch()} />

  return (
    <ol className="relative space-y-4 border-l border-border pl-5">
      {[...history.data].reverse().map((event) => (
        <li key={event.id} className="relative">
          <span className="absolute top-1.5 -left-[25px] size-2.5 rounded-full border-2 border-surface bg-primary" aria-hidden />
          <div className="flex flex-wrap items-center gap-2">
            <ShipmentStatusBadge status={event.to_status} />
            <span className="text-xs text-muted">{formatDateTime(event.created_at)}</span>
          </div>
          <p className="mt-1 text-sm text-muted">
            {event.user_name ?? 'Система'}
            {event.comment && <> · {event.comment}</>}
          </p>
        </li>
      ))}
    </ol>
  )
}
