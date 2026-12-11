import { Activity, Truck } from 'lucide-react'
import { NavLink, Outlet } from 'react-router'

const navItems = [{ to: '/', label: 'Статус системы', icon: Activity }]

export function AppLayout() {
  return (
    <div className="flex min-h-full">
      <aside className="hidden w-60 shrink-0 border-r border-border bg-surface md:block">
        <div className="flex h-14 items-center gap-2 border-b border-border px-5">
          <Truck className="size-5 text-primary" aria-hidden />
          <span className="font-semibold">CargoFlow AI</span>
        </div>
        <nav className="p-3">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end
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
      </aside>
      <main className="flex-1 p-6 md:p-8">
        <Outlet />
      </main>
    </div>
  )
}
