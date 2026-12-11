import { AlertTriangle, CalendarX, CheckCircle2, Package, PackagePlus, Route, Timer, Truck, Warehouse } from 'lucide-react'
import { Link } from 'react-router'

import { Card } from '@/components/ui/Card'
import { ErrorState } from '@/components/ui/ErrorState'
import { Spinner } from '@/components/ui/Spinner'
import { usePeriod, useDashboard } from '@/features/analytics/api'
import { DailyChart } from '@/features/analytics/DailyChart'
import { KpiCard } from '@/features/analytics/KpiCard'
import { PeriodFilter } from '@/features/analytics/PeriodFilter'
import { useAuth } from '@/features/auth/AuthContext'
import { ShipmentStatusBadge } from '@/features/shipments/ShipmentStatusBadge'
import { formatDate, formatDateTime } from '@/utils/format'

export function DashboardPage() {
  const { user, membership } = useAuth()
  const { period, setPeriod } = usePeriod()
  const dashboard = useDashboard(period)
  const d = dashboard.data

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Здравствуйте{user?.full_name ? `, ${user.full_name}` : ''}</h1>
          <p className="mt-1 text-sm text-muted">
            {membership?.organization_name}
            {d && ` · ${formatDate(d.period.date_from)} — ${formatDate(d.period.date_to)}`}
          </p>
        </div>
        <PeriodFilter value={period} onChange={setPeriod} />
      </header>

      {period.period === 'custom' && !(period.date_from && period.date_to) ? (
        <p className="text-sm text-muted">Выберите даты периода.</p>
      ) : dashboard.isPending ? (
        <Spinner />
      ) : dashboard.isError ? (
        <ErrorState message={dashboard.error.message} onRetry={() => void dashboard.refetch()} />
      ) : (
        <>
          <section aria-label="Показатели" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard label="Создано грузов" value={d!.kpi.created} hint="за период" icon={PackagePlus} to="/shipments" />
            <KpiCard label="Доставлено" value={d!.kpi.delivered} hint="за период" icon={CheckCircle2} to="/shipments?status=DELIVERED" />
            <KpiCard label="На складе" value={d!.kpi.in_warehouse} hint="сейчас: принят или на складе" icon={Warehouse} to="/warehouse" />
            <KpiCard label="Ждут отправки" value={d!.kpi.awaiting_dispatch} hint="сейчас: готов или в рейсе" icon={Package} to="/shipments?status=READY_FOR_DISPATCH&status=ASSIGNED_TO_TRIP" />
            <KpiCard label="В пути" value={d!.kpi.on_the_way} hint="сейчас: в пути, прибыл, на доставке" icon={Truck} to="/shipments?status=IN_TRANSIT&status=ARRIVED_AT_DESTINATION&status=OUT_FOR_DELIVERY" />
            <KpiCard label="Активные рейсы" value={d!.kpi.active_trips} hint="запланирован, погрузка, в пути, задержка" icon={Route} to="/trips" />
            <KpiCard label="Просрочено" value={d!.kpi.overdue} hint="плановая дата прошла" icon={CalendarX} tone="danger" />
            <KpiCard label="Проблемы" value={d!.kpi.exceptions} hint="сейчас в статусе «Проблема»" icon={AlertTriangle} tone="danger" to="/shipments?status=EXCEPTION" />
          </section>

          <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
            <Card title="Грузы по дням: создано и доставлено">
              <DailyChart series={d!.series} />
            </Card>
            <Card title="Требуют внимания">
              {d!.alerts.overdue.length === 0 && d!.alerts.exceptions.length === 0 ? (
                <p className="text-sm text-muted">Просроченных и проблемных грузов нет.</p>
              ) : (
                <ul className="space-y-2 text-sm">
                  {d!.alerts.exceptions.map((a) => (
                    <li key={`e${a.id}`} className="flex items-start gap-2">
                      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-danger" aria-label="Проблема" />
                      <Link to={`/shipments/${a.id}`} className="text-primary hover:text-primary-hover">{a.internal_number}</Link>
                      <span className="text-muted">проблема · {a.destination_city}</span>
                    </li>
                  ))}
                  {d!.alerts.overdue.map((a) => (
                    <li key={`o${a.id}`} className="flex items-start gap-2">
                      <Timer className="mt-0.5 size-4 shrink-0 text-warning" aria-label="Просрочен" />
                      <Link to={`/shipments/${a.id}`} className="text-primary hover:text-primary-hover">{a.internal_number}</Link>
                      <span className="text-muted">план {formatDate(a.planned_delivery_date)} · {a.destination_city}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          <Card title="Последние действия">
            {d!.recent_activity.length === 0 ? (
              <p className="text-sm text-muted">Пока ничего не происходило.</p>
            ) : (
              <ul className="divide-y divide-border text-sm">
                {d!.recent_activity.map((a, i) => (
                  <li key={`${a.shipment_id}-${a.created_at}-${i}`} className="flex flex-wrap items-center gap-3 py-2">
                    <span className="w-32 shrink-0 text-xs text-muted">{formatDateTime(a.created_at)}</span>
                    <Link to={`/shipments/${a.shipment_id}`} className="text-primary hover:text-primary-hover">{a.internal_number}</Link>
                    <ShipmentStatusBadge status={a.to_status} />
                    <span className="text-muted">{a.user_name ?? 'Система'}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </>
      )}
    </div>
  )
}
