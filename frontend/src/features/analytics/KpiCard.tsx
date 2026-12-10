import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router'

interface KpiCardProps {
  label: string
  value: number | string
  hint: string
  icon: LucideIcon
  to?: string
  tone?: 'default' | 'danger'
}

/** One number with what it counts. Links to the list behind it when there is one. */
export function KpiCard({ label, value, hint, icon: Icon, to, tone = 'default' }: KpiCardProps) {
  const body = (
    <>
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm text-muted">{label}</span>
        <Icon className={`size-4 ${tone === 'danger' && value ? 'text-danger' : 'text-muted'}`} aria-hidden />
      </div>
      <p className="mt-2 text-2xl font-semibold tabular-nums">{value}</p>
      <p className="mt-1 text-xs text-muted">{hint}</p>
    </>
  )
  const className = 'block rounded-card border border-border bg-surface p-4 shadow-sm'
  return to ? (
    <Link to={to} className={`${className} hover:border-primary/40`}>
      {body}
    </Link>
  ) : (
    <div className={className}>{body}</div>
  )
}
