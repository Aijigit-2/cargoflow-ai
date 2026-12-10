import { LogOut, Truck } from 'lucide-react'
import { Link, Outlet, useNavigate } from 'react-router'

import { useAuth } from '@/features/auth/AuthContext'
import { NotificationBell } from '@/features/notifications/NotificationBell'
import { usePortalMe } from '@/features/portal/api'

/** Separate, simple layout for clients: no internal navigation at all. */
export function PortalLayout() {
  const { user, membership, logout } = useAuth()
  const me = usePortalMe()
  const navigate = useNavigate()

  const onLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="min-h-full bg-background">
      <header className="border-b border-border bg-surface">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <Link to="/portal" className="flex items-center gap-2">
            <Truck className="size-5 text-primary" aria-hidden />
            <span className="font-semibold">{me.data?.organization_name ?? 'CargoFlow AI'}</span>
            <span className="text-sm text-muted">· кабинет клиента</span>
          </Link>
          <div className="flex items-center gap-3 text-sm">
            <NotificationBell to="/portal/notifications" className="rounded-md px-2 py-1 text-muted hover:bg-background" />
            <span className="hidden text-muted sm:inline">{me.data?.customer_name ?? user?.email}</span>
            {membership && (
              <Link to="/" className="text-primary hover:text-primary-hover">
                Панель компании
              </Link>
            )}
            <button
              type="button"
              onClick={() => void onLogout()}
              className="flex items-center gap-1 rounded-md px-2 py-1 text-muted hover:bg-background"
            >
              <LogOut className="size-4" aria-hidden /> Выйти
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  )
}
