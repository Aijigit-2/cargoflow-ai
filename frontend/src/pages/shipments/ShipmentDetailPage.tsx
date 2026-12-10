import type { ReactNode } from 'react'
import { Pencil, Printer } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { useAuth } from '@/features/auth/AuthContext'
import { ShipmentDocuments } from '@/features/documents/ShipmentDocuments'
import { TrackingLinkCard } from '@/features/tracking/TrackingLinkCard'
import { useDeleteShipment, useShipment } from '@/features/shipments/api'
import { PackagesCard } from '@/features/shipments/PackagesCard'
import { ShipmentStatusBadge } from '@/features/shipments/ShipmentStatusBadge'
import { StatusPanel } from '@/features/shipments/StatusPanel'
import { StatusTimeline } from '@/features/shipments/StatusTimeline'
import { WarehousePanel } from '@/features/warehouse/WarehousePanel'
import { PhotoGallery, WarehouseHistory } from '@/features/warehouse/WarehouseHistory'
import { downloadFile } from '@/services/download'
import { cargoTypeLabels, countryLabels } from '@/types/shipments'
import { formatDate, formatDateTime, formatMoney, formatNumber } from '@/utils/format'

export function ShipmentDetailPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const { membership } = useAuth()
  const role = membership?.role
  const isManagement = role === 'OWNER' || role === 'MANAGER'
  const shipment = useShipment(id)
  const remove = useDeleteShipment()
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [printing, setPrinting] = useState(false)
  const [printError, setPrintError] = useState<string | null>(null)

  if (shipment.isPending) return <Spinner />
  if (shipment.isError) return <ErrorState message={shipment.error.message} onRetry={() => void shipment.refetch()} />
  const s = shipment.data
  const closed = s.status === 'DELIVERED' || s.status === 'CANCELLED'

  const printLabels = async () => {
    setPrinting(true)
    setPrintError(null)
    try {
      await downloadFile(`/shipments/${s.id}/labels/`, `labels-${s.internal_number}.pdf`)
    } catch (e) {
      setPrintError(e instanceof Error ? e.message : 'Не удалось сформировать PDF')
    } finally {
      setPrinting(false)
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link to="/shipments" className="text-sm text-muted hover:text-text">
            ← Грузы
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-3">
            <h1 className="font-mono text-2xl font-semibold">{s.tracking_number}</h1>
            <ShipmentStatusBadge status={s.status} />
          </div>
          <p className="text-sm text-muted">
            {s.internal_number} · {s.description}
          </p>
          {s.current_trip && (
            <p className="mt-1 text-sm">
              Рейс:{' '}
              <Link to={`/trips/${s.current_trip.id}`} className="font-mono text-primary hover:text-primary-hover">
                {s.current_trip.number}
              </Link>{' '}
              <span className="text-muted">({s.current_trip.status_label})</span>
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" loading={printing} onClick={() => void printLabels()}>
            <Printer className="size-4" aria-hidden /> Этикетки
          </Button>
          {isManagement && (
          <>
            {!closed && (
              <Link
                to={`/shipments/${s.id}/edit`}
                className="inline-flex items-center gap-2 rounded-md border border-border bg-surface px-4 py-2 text-sm font-medium hover:bg-background"
              >
                <Pencil className="size-4" aria-hidden /> Изменить
              </Link>
            )}
            {s.status === 'CREATED' && (
              <Button variant="ghost" onClick={() => setConfirmDelete(true)}>
                Удалить
              </Button>
            )}
          </>
          )}
        </div>
      </header>
      {remove.isError && <FormAlert message={remove.error.message} />}
      <FormAlert message={printError} />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card title="Груз">
            <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-3">
              <Info label="Клиент">
                <Link to={`/customers/${s.customer}`} className="text-primary hover:text-primary-hover">
                  {s.customer_name}
                </Link>
              </Info>
              <Info label="Тип">{cargoTypeLabels[s.cargo_type]}</Info>
              <Info label="Плановая доставка">{formatDate(s.planned_delivery_date)}</Info>
              <Info label="Вес">{formatNumber(s.weight_kg)} кг</Info>
              <Info label="Объём">{s.volume_m3 ? `${formatNumber(s.volume_m3)} м³` : '—'}</Info>
              <Info label="Мест">{s.pieces}</Info>
              <Info label="Размеры">
                {s.length_cm ? `${formatNumber(s.length_cm, 1)} × ${formatNumber(s.width_cm, 1)} × ${formatNumber(s.height_cm, 1)} см` : '—'}
              </Info>
              {'price' in s && <Info label="Стоимость перевозки">{formatMoney(s.price, s.currency)}</Info>}
              <Info label="Создан">
                {formatDateTime(s.created_at)}
                {s.created_by_email && <span className="block text-muted">{s.created_by_email}</span>}
              </Info>
            </dl>
          </Card>

          <Card title="Маршрут и контакты">
            <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
              <Info label="Откуда">
                {s.origin_city}, {countryLabels[s.origin_country]}
              </Info>
              <Info label="Куда">
                {s.destination_city}, {countryLabels[s.destination_country]}
              </Info>
              <Info label="Отправитель">
                {s.sender_name}
                {s.sender_phone && <span className="block text-muted">{s.sender_phone}</span>}
              </Info>
              <Info label="Получатель">
                {s.recipient_name}
                <span className="block text-muted">{s.recipient_phone}</span>
                {s.recipient_address && <span className="block text-muted">{s.recipient_address}</span>}
              </Info>
            </dl>
            {s.notes && <p className="mt-4 rounded-md bg-background p-3 text-sm">{s.notes}</p>}
          </Card>

          <Card title="Места груза">
            <PackagesCard shipmentId={s.id} canEdit={!closed && (isManagement || role === 'WAREHOUSE')} />
          </Card>

          <Card title="Фото">
            <PhotoGallery shipmentId={s.id} />
          </Card>

          {role !== 'WAREHOUSE' && (
            <Card title="Документы">
              <ShipmentDocuments shipmentId={s.id} canShare={isManagement} />
            </Card>
          )}
        </div>

        <div className="space-y-6">
          <Card title="Склад">
            <WarehousePanel shipment={s} />
          </Card>
          <Card title="Сменить статус">
            <StatusPanel shipment={s} />
          </Card>
          <TrackingLinkCard shipmentId={s.id} />
          <Card title="История статусов">
            <StatusTimeline shipmentId={s.id} />
          </Card>
          <Card title="Складские операции">
            <WarehouseHistory shipmentId={s.id} />
          </Card>
        </div>
      </div>

      <ConfirmDialog
        open={confirmDelete}
        title="Удалить груз?"
        description="Груз ещё не принят, поэтому его можно удалить. Действие необратимо."
        confirmLabel="Удалить"
        loading={remove.isPending}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={() =>
          remove.mutate(s.id, { onSuccess: () => navigate('/shipments', { replace: true }), onSettled: () => setConfirmDelete(false) })
        }
      />
    </div>
  )
}

function Info({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-muted">{label}</dt>
      <dd className="mt-0.5 break-words">{children}</dd>
    </div>
  )
}
