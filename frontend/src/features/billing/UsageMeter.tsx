/** Usage of a plan limit: number, limit, and a thin bar. Over 90% turns amber, at the limit red. */
export function UsageMeter({ label, used, limit }: { label: string; used: number; limit: number }) {
  const share = limit > 0 ? Math.min(1, used / limit) : 1
  const tone = share >= 1 ? 'bg-danger' : share >= 0.9 ? 'bg-warning' : 'bg-primary'
  return (
    <div>
      <div className="flex justify-between text-sm">
        <span className="text-muted">{label}</span>
        <span className="tabular-nums">
          {used.toLocaleString('ru-RU')} из {limit.toLocaleString('ru-RU')}
        </span>
      </div>
      <div className="mt-1.5 h-1.5 rounded-full bg-border" role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={limit} aria-valuenow={used}>
        <div className={`h-full rounded-full ${tone}`} style={{ width: `${share * 100}%` }} />
      </div>
    </div>
  )
}
