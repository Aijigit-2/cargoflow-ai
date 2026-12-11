import type { Currency } from './shipments'

export type PlanFeature = 'has_ocr' | 'has_analytics' | 'has_client_portal'
export type SubscriptionState = 'TRIAL' | 'ACTIVE' | 'GRACE' | 'EXPIRED' | 'CANCELLED'

export interface Plan {
  code: string
  name: string
  price_month: string
  currency: Currency
  max_staff: number
  max_shipments_month: number
  has_ocr: boolean
  has_analytics: boolean
  has_client_portal: boolean
}

export interface Subscription {
  plan: Plan
  status: SubscriptionState
  is_working: boolean
  ends_at: string | null
  days_left: number | null
  requested_plan: Plan | null
  requested_at: string | null
  usage: { shipments_this_month: number; staff_seats: number }
}

export interface Invoice {
  id: number
  number: string
  plan_name: string
  period_start: string
  period_end: string
  amount: string
  currency: Currency
  status: 'PAID' | 'CANCELLED'
  paid_at: string | null
  payment_reference: string
}
