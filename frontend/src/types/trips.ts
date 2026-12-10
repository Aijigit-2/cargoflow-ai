import type { RouteCountry, ShipmentListItem } from './shipments'

export type TripStatus = 'PLANNED' | 'LOADING' | 'IN_TRANSIT' | 'DELAYED' | 'ARRIVED' | 'COMPLETED' | 'CANCELLED'
export type TripAction = TripStatus | 'DEPART' | 'ARRIVE' | 'CANCEL'

export const tripStatusLabels: Record<TripStatus, string> = {
  PLANNED: 'Запланирован',
  LOADING: 'Погрузка',
  IN_TRANSIT: 'В пути',
  DELAYED: 'Задерживается',
  ARRIVED: 'Прибыл',
  COMPLETED: 'Завершён',
  CANCELLED: 'Отменён',
}

export const tripActionLabels: Record<TripAction, string> = {
  PLANNED: 'Вернуть в план',
  LOADING: 'Начать погрузку',
  IN_TRANSIT: 'Снова в пути',
  DELAYED: 'Отметить задержку',
  ARRIVED: 'Прибыл',
  COMPLETED: 'Завершить рейс',
  CANCELLED: 'Отменён',
  DEPART: 'Отправить рейс',
  ARRIVE: 'Отметить прибытие',
  CANCEL: 'Отменить рейс',
}

/** Actions that need a reason in the comment. */
export const actionsWithReason: TripAction[] = ['DELAYED', 'CANCEL']

export interface TripListItem {
  id: number
  number: string
  origin_country: RouteCountry
  origin_city: string
  destination_country: RouteCountry
  destination_city: string
  planned_departure_at: string
  planned_arrival_at: string | null
  departed_at: string | null
  arrived_at: string | null
  vehicle_number: string
  driver_name: string
  status: TripStatus
  status_label: string
  shipments_count: number
  total_weight_kg: string | null
  total_volume_m3: string | null
  total_pieces: number | null
  max_weight_kg: string | null
  max_volume_m3: string | null
}

export interface Trip extends TripListItem {
  carrier_name: string
  trailer_number: string
  driver_phone: string
  notes: string
  allowed_actions: TripAction[]
  created_at: string
  updated_at: string
}

export interface TripItem {
  id: number
  shipment: ShipmentListItem
  is_active: boolean
  added_by_name: string | null
  created_at: string
}

export interface TripStatusEvent {
  id: number
  from_status: TripStatus | ''
  from_status_label: string
  to_status: TripStatus
  to_status_label: string
  comment: string
  user_name: string | null
  created_at: string
}
