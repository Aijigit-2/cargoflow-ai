import type { ShipmentListItem } from './shipments'

export interface WarehouseLocation {
  id: number
  code: string
  name: string
  is_active: boolean
  shipments_count: number
  created_at: string
}

export interface WarehouseShipment extends ShipmentListItem {
  location_code: string | null
  received_at: string | null
  damage_reported: boolean
}

export type WarehouseEventType = 'RECEIVED' | 'MEASURED' | 'MOVED' | 'DAMAGE' | 'PHOTO'

export interface WarehouseEvent {
  id: number
  type: WarehouseEventType
  type_label: string
  location_code: string | null
  weight_kg: string | null
  length_cm: string | null
  width_cm: string | null
  height_cm: string | null
  is_damaged: boolean
  comment: string
  user_name: string | null
  created_at: string
}

export interface ShipmentPhoto {
  id: number
  url: string
  content_type: string
  size: number
  caption: string
  uploaded_by_name: string | null
  created_at: string
}

export interface Measurement {
  weight_kg?: string | null
  length_cm?: string | null
  width_cm?: string | null
  height_cm?: string | null
  comment?: string
}
