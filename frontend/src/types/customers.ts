export interface Customer {
  id: number
  name: string
  company_name: string
  phone: string
  email: string
  country: '' | 'KG' | 'KZ' | 'UZ'
  city: string
  address: string
  notes: string
  is_active: boolean
  shipments_count: number
  created_at: string
}

export type CustomerInput = Omit<Customer, 'id' | 'shipments_count' | 'created_at'>
