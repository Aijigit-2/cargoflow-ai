import { Link } from 'react-router'

import { useAuth } from '@/features/auth/AuthContext'
import { formatDate } from '@/utils/format'

import { useSubscription } from './api'
import { daysWord } from './labels'

const TRIAL_WARN_DAYS = 3

/** Shown above every page when the company is about to lose (or has lost) the ability to create work. */
export function SubscriptionBanner() {
  const { data } = useSubscription()
  const { membership } = useAuth()
  if (!data) return null
  const isOwner = membership?.role === 'OWNER'
  const action = isOwner ? (
    <Link to="/subscription" className="font-medium underline">
      Открыть подписку
    </Link>
  ) : (
    <span>Обратитесь к владельцу компании.</span>
  )

  let text: string | null = null
  let danger = false
  if (data.status === 'TRIAL' && data.days_left !== null && data.days_left <= TRIAL_WARN_DAYS) {
    text = `Пробный период заканчивается ${formatDate(data.ends_at)} (осталось ${data.days_left} ${daysWord(data.days_left)}).`
  } else if (data.status === 'GRACE') {
    text = `Оплаченный период закончился. Работа доступна до ${formatDate(data.ends_at)} — продлите тариф.`
  } else if (!data.is_working) {
    danger = true
    text = 'Подписка не активна: просмотр данных доступен, создание грузов, документов и приглашений — нет.'
  }
  if (!text) return null
  return (
    <div role="status" className={`mb-6 rounded-card border px-4 py-3 text-sm ${danger ? 'border-danger/30 bg-danger/10 text-danger' : 'border-warning/30 bg-warning/10 text-warning'}`}>
      {text} {action}
    </div>
  )
}
