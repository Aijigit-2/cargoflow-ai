import { Download } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { downloadShipmentsCsv, usePeriod, useReport } from '@/features/analytics/api'
import { CountBarChart } from '@/features/analytics/CountBarChart'
import { PeriodFilter } from '@/features/analytics/PeriodFilter'
import { toApiError } from '@/services/api'
import { formatDate, formatMoney } from '@/utils/format'

const MONTHS = ['янв', 'фев', 'мар', 'апр', 'май', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек']
const monthLabel = (ym: string) => `${MONTHS[Number(ym.slice(5, 7)) - 1]} ${ym.slice(2, 4)}`
/** Hours under two days read better as hours; longer spans as days. */
function duration(hours: number | null): string {
  if (hours === null) return '—'
  if (hours < 1) return 'меньше часа'
  if (hours < 48) return `${Math.round(hours)} ч`
  return `${(hours / 24).toLocaleString('ru-RU', { maximumFractionDigits: 1 })} дн.`
}

function Metric({ label, value, hint }: { label: string; value: string | number; hint: string }) {
  return (
    <div className="rounded-card border border-border bg-surface p-4 shadow-sm">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-2 text-2xl font-semibold tabular-nums">{value}</p>
      <p className="mt-1 text-xs text-muted">{hint}</p>
    </div>
  )
}

export function AnalyticsPage() {
  const { period, setPeriod } = usePeriod()
  const report = useReport(period)
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState<string | null>(null)
  const r = report.data

  const onExport = async () => {
    if (!r) return
    setExporting(true)
    setExportError(null)
    try {
      await downloadShipmentsCsv(period, r.period.date_from, r.period.date_to)
    } catch (error) {
      setExportError(toApiError(error).message)
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Аналитика</h1>
          <p className="mt-1 text-sm text-muted">
            Все цифры — из грузов и истории статусов компании{r && ` · ${formatDate(r.period.date_from)} — ${formatDate(r.period.date_to)}`}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <PeriodFilter value={period} onChange={setPeriod} />
          <Button variant="secondary" onClick={() => void onExport()} loading={exporting} disabled={!r}>
            <Download className="size-4" aria-hidden /> Грузы в CSV
          </Button>
        </div>
      </header>
      {exportError && <FormAlert message={exportError} />}

      {period.period === 'custom' && !(period.date_from && period.date_to) ? (
        <p className="text-sm text-muted">Выберите даты периода.</p>
      ) : report.isPending ? (
        <Spinner />
      ) : report.isError ? (
        <ErrorState message={report.error.message} onRetry={() => void report.refetch()} />
      ) : (
        <>
          <section aria-label="Показатели периода" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Metric label="Создано / доставлено" value={`${r!.created} / ${r!.delivered}`} hint="грузов за период" />
            <Metric label="Среднее время доставки" value={duration(r!.avg_delivery_hours)} hint="от создания до «Доставлен»" />
            <Metric label="Среднее время на складе" value={duration(r!.avg_warehouse_hours)} hint="от приёма до отправки рейсом" />
            <Metric label="Задержки и проблемы" value={`${r!.delivered_late} / ${r!.exceptions}`} hint={`доставлено позже плана / грузов с проблемой; сейчас просрочено: ${r!.overdue_now}`} />
          </section>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Грузы по месяцам (последние 12)">
              {r!.by_month.length ? (
                <CountBarChart data={r!.by_month.map((m) => ({ label: monthLabel(m.month), count: m.count }))} ariaLabel="Количество грузов по месяцам" />
              ) : (
                <p className="text-sm text-muted">Нет данных.</p>
              )}
            </Card>
            <Card title="Направления за период (топ-10)">
              {r!.by_destination.length ? (
                <CountBarChart layout="vertical" data={r!.by_destination.map((d) => ({ label: d.destination_city, count: d.count }))} ariaLabel="Количество грузов по городам назначения" />
              ) : (
                <p className="text-sm text-muted">Нет грузов за период.</p>
              )}
            </Card>
          </div>

          <Card title="Стоимость перевозки доставленных грузов">
            <p className="mb-3 text-sm text-muted">
              Сумма поля «Стоимость перевозки» по валютам. Это не выручка и не прибыль: оплаты и расходы в системе пока не ведутся.
            </p>
            {r!.delivered_price_by_currency.length ? (
              <table className="w-full max-w-md text-sm">
                <thead className="text-left text-muted">
                  <tr>
                    <th className="py-1 font-medium">Валюта</th>
                    <th className="py-1 text-right font-medium">Грузов</th>
                    <th className="py-1 text-right font-medium">Сумма</th>
                  </tr>
                </thead>
                <tbody className="tabular-nums">
                  {r!.delivered_price_by_currency.map((row) => (
                    <tr key={row.currency} className="border-t border-border">
                      <td className="py-1">{row.currency}</td>
                      <td className="py-1 text-right">{row.shipments}</td>
                      <td className="py-1 text-right">{formatMoney(row.total, row.currency)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="text-sm text-muted">За период нет доставленных грузов с указанной стоимостью.</p>
            )}
          </Card>
        </>
      )}
    </div>
  )
}
