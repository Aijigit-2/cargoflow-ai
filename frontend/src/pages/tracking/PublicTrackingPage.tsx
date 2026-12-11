import { Truck } from 'lucide-react'
import { useParams } from 'react-router'

import { Card } from '@/components/ui/Card'
import { Spinner } from '@/components/ui/Spinner'
import { ApiError } from '@/services/api'
import { usePublicTracking } from '@/features/tracking/api'
import { RouteSummary } from '@/features/tracking/RouteSummary'
import { Timeline } from '@/features/tracking/Timeline'

/** Public page for the link a company sends to a recipient. No login; shows route and statuses only. */
export function PublicTrackingPage() {
  const token = useParams().token ?? ''
  const tracking = usePublicTracking(token)

  return (
    <div className="min-h-full bg-background px-4 py-10">
      <div className="mx-auto max-w-xl space-y-5">
        <div className="flex items-center gap-2">
          <Truck className="size-5 text-primary" aria-hidden />
          <span className="font-semibold">CargoFlow AI</span>
          <span className="text-sm text-muted">· отслеживание груза</span>
        </div>
        {tracking.isPending ? (
          <Spinner />
        ) : tracking.isError ? (
          <Card>
            <h1 className="text-lg font-semibold">Ссылка не работает</h1>
            <p className="mt-2 text-sm text-muted">
              {tracking.error instanceof ApiError && tracking.error.status === 429
                ? 'Слишком много запросов. Подождите минуту и обновите страницу.'
                : 'Ссылка недействительна, отозвана или компания отключила отслеживание. Уточните у компании-перевозчика.'}
            </p>
          </Card>
        ) : (
          <>
            <Card>
              <p className="text-sm text-muted">{tracking.data.company_name}</p>
              <h1 className="mt-1 mb-4 font-mono text-xl font-semibold">{tracking.data.tracking_number}</h1>
              <RouteSummary
                status={tracking.data.status}
                statusChangedAt={tracking.data.status_changed_at}
                originCity={tracking.data.origin_city}
                originCountry={tracking.data.origin_country}
                destinationCity={tracking.data.destination_city}
                destinationCountry={tracking.data.destination_country}
                pieces={tracking.data.pieces}
                plannedDeliveryDate={tracking.data.planned_delivery_date}
              />
            </Card>
            <Card title="История">
              <Timeline entries={tracking.data.timeline} />
            </Card>
            <p className="text-center text-xs text-muted">
              Плановая дата — ориентир компании, а не гарантия доставки.
            </p>
          </>
        )}
      </div>
    </div>
  )
}
