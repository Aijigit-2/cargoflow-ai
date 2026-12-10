import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import type { PeriodName, PeriodQuery } from '@/types/analytics'

const presets: { value: PeriodName; label: string }[] = [
  { value: 'today', label: 'Сегодня' },
  { value: 'week', label: 'Неделя' },
  { value: 'month', label: '30 дней' },
  { value: 'custom', label: 'Период' },
]

/** One row above the charts: presets plus an explicit date range. */
export function PeriodFilter({ value, onChange }: { value: PeriodQuery; onChange: (next: PeriodQuery) => void }) {
  const [from, setFrom] = useState(value.date_from ?? '')
  const [to, setTo] = useState(value.date_to ?? '')
  const invalid = Boolean(from && to && from > to)

  return (
    <div className="flex flex-wrap items-center gap-3">
      <div role="group" aria-label="Период" className="inline-flex rounded-md border border-border bg-surface p-0.5">
        {presets.map((p) => (
          <button
            key={p.value}
            type="button"
            aria-pressed={value.period === p.value}
            onClick={() => onChange(p.value === 'custom' ? { period: 'custom', date_from: from || undefined, date_to: to || undefined } : { period: p.value })}
            className={`rounded px-3 py-1.5 text-sm ${value.period === p.value ? 'bg-primary text-white' : 'text-muted hover:text-text'}`}
          >
            {p.label}
          </button>
        ))}
      </div>
      {value.period === 'custom' && (
        <form
          className="flex flex-wrap items-center gap-2 text-sm"
          onSubmit={(e) => {
            e.preventDefault()
            if (from && to && !invalid) onChange({ period: 'custom', date_from: from, date_to: to })
          }}
        >
          <input type="date" aria-label="С даты" value={from} onChange={(e) => setFrom(e.target.value)} className="rounded-md border border-border bg-surface px-2 py-1.5" />
          <span className="text-muted">—</span>
          <input type="date" aria-label="По дату" value={to} onChange={(e) => setTo(e.target.value)} className="rounded-md border border-border bg-surface px-2 py-1.5" />
          <Button type="submit" variant="secondary" disabled={!from || !to || invalid}>
            Показать
          </Button>
          {invalid && <span className="text-danger">Начало позже конца</span>}
        </form>
      )}
    </div>
  )
}
