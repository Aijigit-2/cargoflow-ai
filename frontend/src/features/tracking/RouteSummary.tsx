import { ArrowRight, CalendarClock, Package } from 'lucide-react'

import { ShipmentStatusBadge } from '@/features/shipments/ShipmentStatusBadge'
import { countryLabels, type RouteCountry, type ShipmentStatus } from '@/types/shipments'
import { formatDate, formatDateTime } from '@/utils/format'

interface RouteSummaryProps {
  status: ShipmentStatus
  statusChangedAt: string
  originCity: string
  originCountry: RouteCountry
  destinationCity: string
  destinationCountry: RouteCountry
  pieces: number
  plannedDeliveryDate: string | null
}

/** The headline of a shipment for clients: current status, route, pieces and planned delivery. */
export function RouteSummary(props: RouteSummaryProps) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <ShipmentStatusBadge status={props.status} />
        <span className="text-xs text-muted">обновлено {formatDateTime(props.statusChangedAt)}</span>
      </div>
      <div className="flex flex-wrap items-center gap-3 text-lg font-medium">
        <span>
          {props.originCity}
          <span className="block text-xs font-normal text-muted">{countryLabels[props.originCountry]}</span>
        </span>
        <ArrowRight className="size-5 text-muted" aria-label="в" />
        <span>
          {props.destinationCity}
          <span className="block text-xs font-normal text-muted">{countryLabels[props.destinationCountry]}</span>
        </span>
      </div>
      <dl className="flex flex-wrap gap-6 text-sm">
        <div className="flex items-center gap-2">
          <Package className="size-4 text-muted" aria-hidden />
          <dt className="text-muted">Мест:</dt>
          <dd>{props.pieces}</dd>
        </div>
        <div className="flex items-center gap-2">
          <CalendarClock className="size-4 text-muted" aria-hidden />
          <dt className="text-muted">Плановая доставка:</dt>
          <dd>{formatDate(props.plannedDeliveryDate)}</dd>
        </div>
      </dl>
    </div>
  )
}
