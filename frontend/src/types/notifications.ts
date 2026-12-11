export interface NotificationDelivery {
  channel: 'EMAIL'
  status: 'PENDING' | 'SENT' | 'FAILED' | 'SKIPPED'
  status_label: string
  attempts: number
  sent_at: string | null
}

export interface AppNotification {
  id: number
  event: string
  event_label: string
  title: string
  body: string
  link: string
  organization_name: string
  read_at: string | null
  created_at: string
  deliveries: NotificationDelivery[]
}
