import { ShipmentStatusBadge } from '@/features/shipments/ShipmentStatusBadge'
import type { TimelineEntry } from '@/types/portal'
import { formatDateTime } from '@/utils/format'

/** Status history for clients and the public page: statuses and times only, newest first. */
export function Timeline({ entries }: { entries: TimelineEntry[] }) {
  return (
    <ol className="relative space-y-4 border-l border-border pl-5" aria-label="История статусов">
      {[...entries].reverse().map((entry, index) => (
        <li key={`${entry.status}-${entry.at}`} className="relative">
          <span
            className={`absolute top-1.5 -left-[25px] size-2.5 rounded-full border-2 border-surface ${index === 0 ? 'bg-primary' : 'bg-border'}`}
            aria-hidden
          />
          <div className="flex flex-wrap items-center gap-2">
            <ShipmentStatusBadge status={entry.status} />
            <span className="text-xs text-muted">{formatDateTime(entry.at)}</span>
          </div>
        </li>
      ))}
    </ol>
  )
}
