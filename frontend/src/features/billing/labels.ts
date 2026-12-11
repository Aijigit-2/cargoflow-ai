import type { SubscriptionState } from '@/types/billing'

export const stateLabels: Record<SubscriptionState, string> = {
  TRIAL: 'Пробный период',
  ACTIVE: 'Активна',
  GRACE: 'Оплата просрочена',
  EXPIRED: 'Не активна',
  CANCELLED: 'Отменена',
}

export const stateTone: Record<SubscriptionState, 'ok' | 'warning' | 'error'> = {
  TRIAL: 'ok',
  ACTIVE: 'ok',
  GRACE: 'warning',
  EXPIRED: 'error',
  CANCELLED: 'error',
}

export function daysWord(n: number): string {
  const mod10 = n % 10
  const mod100 = n % 100
  if (mod10 === 1 && mod100 !== 11) return 'день'
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return 'дня'
  return 'дней'
}
