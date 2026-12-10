import type { ReactNode } from 'react'
import { FileDown, Pencil, Plus } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { useAuth } from '@/features/auth/AuthContext'
import { AddShipmentsModal } from '@/features/trips/AddShipmentsModal'
import { useTrip, useTripHistory } from '@/features/trips/api'
import { TripActionsPanel } from '@/features/trips/TripActionsPanel'
import { TripComposition } from '@/features/trips/TripComposition'
import { TripStatusBadge } from '@/features/trips/TripStatusBadge'
import { downloadFile } from '@/services/download'
import { countryLabels } from '@/types/shipments'
import { formatDateTime, formatNumber } from '@/utils/format'

export function TripDetailPage() {
  const id = Number(useParams().id)
  const { membership } = useAuth()
  const canManage = ['OWNER', 'MANAGER', 'DISPATCHER'].includes(membership?.role ?? '')
  const trip = useTrip(id)
  const [adding, setAdding] = useState(false)
  const [printing, setPrinting] = useState(false)
  const [printError, setPrintError] = useState<string | null>(null)

  if (trip.isPending) return <Spinner />
  if (trip.isError) return <ErrorState message={trip.error.message} onRetry={() => void trip.refetch()} />
  const t = trip.data
  const editable = t.status === 'PLANNED' || t.status === 'LOADING'
  const closed = t.status === 'COMPLETED' || t.status === 'CANCELLED'

  const printManifest = async () => {
    setPrinting(true)
    setPrintError(null)
    try {
      await downloadFile(`/trips/${t.id}/manifest/`, `manifest-${t.number}.pdf`)
    } catch (e) {
      setPrintError(e instanceof Error ? e.message : 'Не удалось сформировать PDF')
    } finally {
      setPrinting(false)
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link to="/trips" className="text-sm text-muted hover:text-text">
            ← Рейсы
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-3">
            <h1 className="font-mono text-2xl font-semibold">{t.number}</h1>
            <TripStatusBadge status={t.status} />
          </div>
          <p className="text-sm text-muted">
            {t.origin_city} ({countryLabels[t.origin_country]}) → {t.destination_city} ({countryLabels[t.destination_country]})
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" loading={printing} onClick={() => void printManifest()}>
            <FileDown className="size-4" aria-hidden /> Манифест PDF
          </Button>
          {canManage && !closed && (
            <Link to={`/trips/${t.id}/edit`} className="inline-flex items-center gap-2 rounded-md border border-border bg-surface px-4 py-2 text-sm font-medium hover:bg-background">
              <Pencil className="size-4" aria-hidden /> Изменить
            </Link>
          )}
        </div>
      </header>
      <FormAlert message={printError} />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card title="Загрузка">
            <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-4">
              <Info label="Грузов">{t.shipments_count}</Info>
              <Info label="Мест">{t.total_pieces ?? 0}</Info>
              <Info label="Вес">
                {formatNumber(t.total_weight_kg ?? 0)} кг{t.max_weight_kg && <Limit value={t.total_weight_kg} max={t.max_weight_kg} />}
              </Info>
              <Info label="Объём">
                {formatNumber(t.total_volume_m3 ?? 0)} м³{t.max_volume_m3 && <Limit value={t.total_volume_m3} max={t.max_volume_m3} />}
              </Info>
            </dl>
          </Card>
          <Card title="Состав рейса">
            {canManage && editable && (
              <div className="mb-4">
                <Button onClick={() => setAdding(true)}>
                  <Plus className="size-4" aria-hidden /> Добавить грузы
                </Button>
              </div>
            )}
            <TripComposition tripId={t.id} canEdit={canManage && editable} />
          </Card>
          <Card title="Транспорт и время">
            <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-3">
              <Info label="Перевозчик">{t.carrier_name || '—'}</Info>
              <Info label="Машина / прицеп">{[t.vehicle_number, t.trailer_number].filter(Boolean).join(' / ') || '—'}</Info>
              <Info label="Водитель">
                {t.driver_name || '—'}
                {t.driver_phone && <span className="block text-muted">{t.driver_phone}</span>}
              </Info>
              <Info label="Отправление (план)">{formatDateTime(t.planned_departure_at)}</Info>
              <Info label="Отправлен">{formatDateTime(t.departed_at)}</Info>
              <Info label="Прибытие (план)">{formatDateTime(t.planned_arrival_at)}</Info>
              <Info label="Прибыл">{formatDateTime(t.arrived_at)}</Info>
            </dl>
            {t.notes && <p className="mt-4 rounded-md bg-background p-3 text-sm">{t.notes}</p>}
          </Card>
        </div>
        <div className="space-y-6">
          {canManage && (
            <Card title="Действия">
              <TripActionsPanel trip={t} />
            </Card>
          )}
          <Card title="История рейса">
            <TripHistory tripId={t.id} />
          </Card>
        </div>
      </div>
      {canManage && editable && <AddShipmentsModal trip={t} open={adding} onClose={() => setAdding(false)} />}
    </div>
  )
}

function TripHistory({ tripId }: { tripId: number }) {
  const history = useTripHistory(tripId)
  if (history.isPending) return <Spinner />
  if (history.isError) return <ErrorState message={history.error.message} />
  return (
    <ol className="space-y-3 text-sm">
      {history.data.map((e) => (
        <li key={e.id} className="border-l-2 border-border pl-3">
          <p className="font-medium">{e.to_status_label}</p>
          {e.comment && <p>{e.comment}</p>}
          <p className="text-xs text-muted">
            {formatDateTime(e.created_at)} · {e.user_name ?? 'система'}
          </p>
        </li>
      ))}
    </ol>
  )
}

function Limit({ value, max }: { value: string | null; max: string }) {
  const percent = Math.round((Number(value ?? 0) / Number(max)) * 100)
  return <span className={`block text-xs ${percent > 100 ? 'text-danger' : 'text-muted'}`}>{percent}% от {formatNumber(max)}</span>
}

function Info({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-muted">{label}</dt>
      <dd className="mt-0.5 break-words">{children}</dd>
    </div>
  )
}
