const dateTime = new Intl.DateTimeFormat('ru-RU', {
  timeZone: 'Asia/Bishkek',
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  return dateTime.format(new Date(iso))
}

const date = new Intl.DateTimeFormat('ru-RU', { timeZone: 'Asia/Bishkek', day: '2-digit', month: '2-digit', year: 'numeric' })

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  // Plain dates ("2026-12-31") are calendar dates, not instants: format without timezone shifts.
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) {
    const [y, m, d] = iso.split('-')
    return `${d}.${m}.${y}`
  }
  return date.format(new Date(iso))
}

export function formatNumber(value: string | number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || value === '') return '—'
  return new Intl.NumberFormat('ru-RU', { maximumFractionDigits: digits }).format(Number(value))
}

export function formatMoney(amount: string | null | undefined, currency: string | undefined): string {
  if (!amount) return '—'
  return `${new Intl.NumberFormat('ru-RU', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(amount))} ${currency ?? ''}`.trim()
}
