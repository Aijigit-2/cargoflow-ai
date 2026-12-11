import { Bell } from 'lucide-react'
import { Link } from 'react-router'

import { useUnreadCount } from './api'

export function NotificationBell({ to, className = '' }: { to: string; className?: string }) {
  const unread = useUnreadCount().data?.unread ?? 0
  const label = unread ? `Уведомления: ${unread} непрочитанных` : 'Уведомления'
  return (
    <Link to={to} aria-label={label} className={`relative inline-flex items-center gap-2 ${className}`}>
      <Bell className="size-4" aria-hidden />
      <span className="sr-only md:not-sr-only">Уведомления</span>
      {unread > 0 && (
        <span className="ml-auto min-w-5 rounded-full bg-danger px-1.5 text-center text-xs font-medium text-white" aria-hidden>
          {unread > 99 ? '99+' : unread}
        </span>
      )}
    </Link>
  )
}
