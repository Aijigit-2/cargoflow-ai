export type ShipmentStatus =
  | 'CREATED'
  | 'RECEIVED'
  | 'IN_WAREHOUSE'
  | 'READY_FOR_DISPATCH'
  | 'ASSIGNED_TO_TRIP'
  | 'IN_TRANSIT'
  | 'ARRIVED_AT_DESTINATION'
  | 'OUT_FOR_DELIVERY'
  | 'DELIVERED'
  | 'CANCELLED'
  | 'EXCEPTION'

export const statusLabels: Record<ShipmentStatus, string> = {
  CREATED: 'Создан',
  RECEIVED: 'Принят',
  IN_WAREHOUSE: 'На складе',
  READY_FOR_DISPATCH: 'Готов к отправке',
  ASSIGNED_TO_TRIP: 'Назначен в рейс',
  IN_TRANSIT: 'В пути',
  ARRIVED_AT_DESTINATION: 'Прибыл',
  OUT_FOR_DELIVERY: 'На доставке',
  DELIVERED: 'Доставлен',
  CANCELLED: 'Отменён',
  EXCEPTION: 'Проблема',
}

export const allStatuses = Object.keys(statusLabels) as ShipmentStatus[]

export type CargoType = 'GENERAL' | 'FRAGILE' | 'DOCUMENTS' | 'ELECTRONICS' | 'TEXTILE' | 'FOOD' | 'DANGEROUS' | 'OTHER'
export const cargoTypeLabels: Record<CargoType, string> = {
  GENERAL: 'Генеральный груз',
  FRAGILE: 'Хрупкий',
  DOCUMENTS: 'Документы',
  ELECTRONICS: 'Электроника',
  TEXTILE: 'Текстиль, одежда',
  FOOD: 'Продукты',
  DANGEROUS: 'Опасный',
  OTHER: 'Другое',
}

export type RouteCountry = 'KG' | 'KZ' | 'UZ' | 'TJ' | 'RU' | 'CN' | 'TR'
export const countryLabels: Record<RouteCountry, string> = {
  KG: 'Кыргызстан',
  KZ: 'Казахстан',
  UZ: 'Узбекистан',
  TJ: 'Таджикистан',
  RU: 'Россия',
  CN: 'Китай',
  TR: 'Турция',
}

export type Currency = 'KGS' | 'KZT' | 'UZS' | 'USD' | 'CNY'
export const currencies: Currency[] = ['KGS', 'USD', 'KZT', 'UZS', 'CNY']

export interface ShipmentListItem {
  id: number
  tracking_number: string
  internal_number: string
  customer: number
  customer_name: string
  description: string
  origin_city: string
  destination_city: string
  weight_kg: string
  volume_m3: string | null
  pieces: number
  price?: string | null
  currency?: Currency
  status: ShipmentStatus
  status_label: string
  planned_delivery_date: string | null
  created_at: string
}

export interface Shipment extends ShipmentListItem {
  cargo_type: CargoType
  sender_name: string
  sender_phone: string
  recipient_name: string
  recipient_phone: string
  recipient_address: string
  origin_country: RouteCountry
  destination_country: RouteCountry
  length_cm: string | null
  width_cm: string | null
  height_cm: string | null
  notes: string
  status_changed_at: string
  created_by_email: string | null
  location_code: string | null
  received_at: string | null
  damage_reported: boolean
  current_trip: { id: number; number: string; status: string; status_label: string } | null
  allowed_transitions: ShipmentStatus[]
  has_packages: boolean
  updated_at: string
}

export interface StatusEvent {
  id: number
  from_status: ShipmentStatus | ''
  from_status_label: string
  to_status: ShipmentStatus
  to_status_label: string
  comment: string
  user_name: string | null
  created_at: string
}

export interface Package {
  id: number
  seq: number
  label: string
  description: string
  weight_kg: string
  length_cm: string | null
  width_cm: string | null
  height_cm: string | null
  volume_m3: string | null
}
