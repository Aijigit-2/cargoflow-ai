import { Activity, BarChart3, Contact, CreditCard, FileScan, LayoutDashboard, LogOut, Package, Route, ScrollText, Truck, Users, Warehouse } from 'lucide-react'
import { NavLink, Outlet, useNavigate } from 'react-router'

import { useAuth } from '@/features/auth/AuthContext'
import { useSubscription } from '@/features/billing/api'
import { SubscriptionBanner } from '@/features/billing/SubscriptionBanner'
import { NotificationBell } from '@/features/notifications/NotificationBell'
import { type Role, roleLabels } from '@/types/auth'
import type { PlanFeature } from '@/types/billing'

const navItems: { to: string; label: string; icon: typeof Activity; roles?: Role[]; feature?: PlanFeature }[] = [
  { to: '/', label: 'Обзор', icon: LayoutDashboard },
  { to: '/shipments', label: 'Грузы', icon: Package },
  { to: '/warehouse', label: 'Склад', icon: Warehouse },
  { to: '/trips', label: 'Рейсы', icon: Route },
  { to: '/documents', label: 'Документы', icon: FileScan, roles: ['OWNER', 'MANAGER', 'DISPATCHER'], feature: 'has_ocr' },
  { to: '/customers', label: 'Клиенты', icon: Contact },
  { to: '/analytics', label: 'Аналитика', icon: BarChart3, roles: ['OWNER', 'MANAGER'], feature: 'has_analytics' },
  { to: '/team', label: 'Команда', icon: Users, roles: ['OWNER', 'MANAGER'] },
  { to: '/audit', label: 'Журнал действий', icon: ScrollText, roles: ['OWNER'] },
  { to: '/subscription', label: 'Подписка', icon: CreditCard, roles: ['OWNER'] },
  { to: '/system', label: 'Статус системы', icon: Activity },
]

export function AppLayout() {
  const { user, membership, logout, switchOrganization } = useAuth()
  const navigate = useNavigate()
  const staffMemberships = user?.memberships.filter((m) => m.role !== 'CLIENT') ?? []
  const { data: subscription } = useSubscription()
  // A feature outside the plan is hidden from the menu (the API refuses it anyway); shown while the plan loads.
  const visibleItems = navItems.filter(
    (item) =>
      (!item.roles || (membership && item.roles.includes(membership.role))) &&
      (!item.feature || !subscription || subscription.plan[item.feature]),
  )

  const onLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="flex min-h-full">
      <aside className="hidden w-60 shrink-0 flex-col border-r border-border bg-surface md:flex">
        <div className="flex h-14 items-center gap-2 border-b border-border px-5">
          <Truck className="size-5 text-primary" aria-hidden />
          <span className="font-semibold">CargoFlow AI</span>
        </div>
        <div className="border-b border-border px-5 py-3">
          {staffMemberships.length > 1 ? (
            <select
              aria-label="Организация"
              value={membership?.organization_slug}
              onChange={(e) => switchOrganization(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-2 py-1 text-sm"
            >
              {staffMemberships.map((m) => (
                <option key={m.organization_slug} value={m.organization_slug}>
                  {m.organization_name}
                </option>
              ))}
            </select>
          ) : (
            <p className="truncate text-sm font-medium">{membership?.organization_name}</p>
          )}
          {membership && <p className="mt-0.5 text-xs text-muted">{roleLabels[membership.role]}</p>}
        </div>
        <nav className="flex-1 p-3">
          {visibleItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-2 rounded-md px-3 py-2 text-sm ${
                  isActive ? 'bg-primary/10 font-medium text-primary' : 'text-muted hover:bg-background'
                }`
              }
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-border p-3">
          <NotificationBell to="/notifications" className="w-full rounded-md px-3 py-2 text-sm text-muted hover:bg-background" />
          <p className="truncate px-3 text-xs text-muted">{user?.email}</p>
          <button
            type="button"
            onClick={() => void onLogout()}
            className="mt-1 flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-muted hover:bg-background"
          >
            <LogOut className="size-4" aria-hidden /> Выйти
          </button>
        </div>
      </aside>
      <main className="flex-1 p-6 md:p-8">
        <SubscriptionBanner />
        <Outlet />
      </main>
    </div>
  )
}
