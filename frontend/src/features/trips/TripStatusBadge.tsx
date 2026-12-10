import { type TripStatus, tripStatusLabels } from '@/types/trips'

const tone: Record<TripStatus, string> = {
  PLANNED: 'bg-muted/10 text-muted',
  LOADING: 'bg-primary/10 text-primary',
  IN_TRANSIT: 'bg-warning/10 text-warning',
  DELAYED: 'bg-danger/10 text-danger',
  ARRIVED: 'bg-success/10 text-success',
  COMPLETED: 'bg-success/10 text-success',
  CANCELLED: 'bg-muted/10 text-muted line-through',
}

export function TripStatusBadge({ status }: { status: TripStatus }) {
  return (
    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${tone[status]}`}>
      {tripStatusLabels[status]}
    </span>
  )
}
