import type { CargoType, Currency, RouteCountry, ShipmentStatus } from './shipments'

export interface TimelineEntry {
  status: ShipmentStatus
  status_label: string
  at: string
}

export interface PublicTracking {
  tracking_number: string
  status: ShipmentStatus
  status_label: string
  status_changed_at: string
  company_name: string
  origin_country: RouteCountry
  origin_country_label: string
  origin_city: string
  destination_country: RouteCountry
  destination_country_label: string
  destination_city: string
  pieces: number
  planned_delivery_date: string | null
  timeline: TimelineEntry[]
}

export interface TrackingLink {
  enabled: boolean
  url: string | null
  created_at: string | null
}

export interface PortalMe {
  organization_name: string
  organization_slug: string
  customer_name: string
  public_tracking_enabled: boolean
}

export interface PortalShipmentListItem {
  tracking_number: string
  description: string
  status: ShipmentStatus
  status_label: string
  status_changed_at: string
  origin_country: RouteCountry
  origin_city: string
  destination_country: RouteCountry
  destination_city: string
  pieces: number
  weight_kg: string
  planned_delivery_date: string | null
  created_at: string
}

export interface PortalDocument {
  id: number
  original_name: string
  doc_type: string
  doc_type_label: string
  content_type: string
  size: number
  created_at: string
}

export interface PortalShipment extends PortalShipmentListItem {
  cargo_type: CargoType
  sender_name: string
  recipient_name: string
  recipient_phone: string
  recipient_address: string
  volume_m3: string | null
  price: string | null
  currency: Currency
  timeline: TimelineEntry[]
  documents: PortalDocument[]
}

export interface ClientMember {
  id: number
  email: string
  full_name: string
  is_active: boolean
  created_at: string
}

export interface ClientInvitation {
  id: number
  email: string
  invite_url: string
  expires_at: string
}

export interface PortalAccess {
  members: ClientMember[]
  invitations: ClientInvitation[]
}
