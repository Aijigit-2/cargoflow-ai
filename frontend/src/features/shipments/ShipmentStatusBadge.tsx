import { type ShipmentStatus, statusLabels } from '@/types/shipments'

const tone: Record<ShipmentStatus, string> = {
  CREATED: 'bg-muted/10 text-muted',
  RECEIVED: 'bg-primary/10 text-primary',
  IN_WAREHOUSE: 'bg-primary/10 text-primary',
  READY_FOR_DISPATCH: 'bg-primary/10 text-primary',
  ASSIGNED_TO_TRIP: 'bg-warning/10 text-warning',
  IN_TRANSIT: 'bg-warning/10 text-warning',
  ARRIVED_AT_DESTINATION: 'bg-warning/10 text-warning',
  OUT_FOR_DELIVERY: 'bg-warning/10 text-warning',
  DELIVERED: 'bg-success/10 text-success',
  CANCELLED: 'bg-muted/10 text-muted line-through',
  EXCEPTION: 'bg-danger/10 text-danger',
}

export function ShipmentStatusBadge({ status }: { status: ShipmentStatus }) {
  return (
    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${tone[status]}`}>
      {statusLabels[status]}
    </span>
  )
}
