import type { RouteCountry, ShipmentStatus } from './shipments'

export type PeriodName = 'today' | 'week' | 'month' | 'custom'

export interface PeriodQuery {
  period: PeriodName
  date_from?: string
  date_to?: string
}

export interface Dashboard {
  period: { date_from: string; date_to: string }
  kpi: {
    created: number
    delivered: number
    in_warehouse: number
    awaiting_dispatch: number
    on_the_way: number
    exceptions: number
    active_trips: number
    overdue: number
  }
  series: { date: string; created: number; delivered: number }[]
  recent_activity: {
    shipment_id: number
    internal_number: string
    to_status: ShipmentStatus
    to_status_label: string
    user_name: string | null
    created_at: string
  }[]
  alerts: {
    overdue: { id: number; internal_number: string; destination_city: string; planned_delivery_date: string; status: ShipmentStatus }[]
    exceptions: { id: number; internal_number: string; destination_city: string; status_changed_at: string }[]
  }
}

export interface Report {
  period: { date_from: string; date_to: string }
  created: number
  delivered: number
  avg_delivery_hours: number | null
  avg_warehouse_hours: number | null
  delivered_late: number
  exceptions: number
  overdue_now: number
  by_destination: { destination_country: RouteCountry; destination_city: string; count: number }[]
  by_month: { month: string; count: number }[]
  delivered_price_by_currency: { currency: string; total: string; shipments: number }[]
}
