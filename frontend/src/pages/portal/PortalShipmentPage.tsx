import { FileText } from 'lucide-react'
import { Link, useParams } from 'react-router'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { ApiError } from '@/services/api'
import { useOpenPortalDocument, usePortalShipment, usePortalTrackingLink } from '@/features/portal/api'
import { CopyField } from '@/features/tracking/CopyField'
import { RouteSummary } from '@/features/tracking/RouteSummary'
import { Timeline } from '@/features/tracking/Timeline'
import { cargoTypeLabels } from '@/types/shipments'
import { formatDateTime, formatMoney, formatNumber } from '@/utils/format'

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 py-1.5 text-sm">
      <dt className="text-muted">{label}</dt>
      <dd className="text-right">{value || '—'}</dd>
    </div>
  )
}

function ShareLink({ trackingNumber }: { trackingNumber: string }) {
  const { link, create } = usePortalTrackingLink(trackingNumber)
  if (link.isPending) return <Spinner />
  if (link.isError) return <FormAlert message={link.error.message} />
  if (!link.data.enabled) return <p className="text-sm text-muted">Компания отключила публичные ссылки.</p>
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">Отправьте ссылку получателю — он увидит статус без входа в кабинет.</p>
      {link.data.url ? (
        <CopyField value={link.data.url} label="Ссылка для получателя" />
      ) : (
        <Button loading={create.isPending} onClick={() => create.mutate()}>
          Получить ссылку
        </Button>
      )}
      {create.isError && <FormAlert message={create.error.message} />}
    </div>
  )
}

export function PortalShipmentPage() {
  const trackingNumber = useParams().trackingNumber ?? ''
  const shipment = usePortalShipment(trackingNumber)
  const openDocument = useOpenPortalDocument(trackingNumber)

  if (shipment.isPending) return <Spinner />
  if (shipment.isError) {
    return (
      <div className="space-y-4">
        <Link to="/portal" className="text-sm text-muted hover:text-text">
          ← Мои грузы
        </Link>
        <ErrorState message={shipment.error instanceof ApiError && shipment.error.status === 404 ? 'Груз не найден.' : shipment.error.message} />
      </div>
    )
  }
  const s = shipment.data

  return (
    <div className="space-y-6">
      <header>
        <Link to="/portal" className="text-sm text-muted hover:text-text">
          ← Мои грузы
        </Link>
        <h1 className="mt-1 font-mono text-2xl font-semibold">{s.tracking_number}</h1>
        <p className="text-sm text-muted">{s.description}</p>
      </header>
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Card>
            <RouteSummary
              status={s.status}
              statusChangedAt={s.status_changed_at}
              originCity={s.origin_city}
              originCountry={s.origin_country}
              destinationCity={s.destination_city}
              destinationCountry={s.destination_country}
              pieces={s.pieces}
              plannedDeliveryDate={s.planned_delivery_date}
            />
          </Card>
          <Card title="История">
            <Timeline entries={s.timeline} />
          </Card>
        </div>
        <div className="space-y-6">
          <Card title="Детали">
            <dl className="divide-y divide-border">
              <Row label="Отправитель" value={s.sender_name} />
              <Row label="Получатель" value={s.recipient_name} />
              <Row label="Телефон получателя" value={s.recipient_phone} />
              <Row label="Адрес" value={s.recipient_address} />
              <Row label="Тип груза" value={cargoTypeLabels[s.cargo_type]} />
              <Row label="Вес" value={`${formatNumber(s.weight_kg)} кг`} />
              <Row label="Объём" value={s.volume_m3 ? `${formatNumber(s.volume_m3)} м³` : ''} />
              <Row label="Стоимость перевозки" value={formatMoney(s.price, s.currency)} />
              <Row label="Оформлен" value={formatDateTime(s.created_at)} />
            </dl>
          </Card>
          <Card title="Документы">
            {s.documents.length === 0 ? (
              <p className="text-sm text-muted">Компания пока не открыла вам документы по этому грузу.</p>
            ) : (
              <ul className="space-y-2">
                {s.documents.map((d) => (
                  <li key={d.id}>
                    <button
                      type="button"
                      onClick={() => openDocument.mutate(d.id)}
                      className="flex w-full items-center gap-2 text-left text-sm text-primary hover:text-primary-hover"
                    >
                      <FileText className="size-4 shrink-0" aria-hidden />
                      <span className="truncate">{d.original_name}</span>
                      <span className="shrink-0 text-xs text-muted">{d.doc_type_label}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {openDocument.isError && <div className="mt-2"><FormAlert message={openDocument.error.message} /></div>}
          </Card>
          <Card title="Поделиться статусом">
            <ShareLink trackingNumber={s.tracking_number} />
          </Card>
        </div>
      </div>
    </div>
  )
}
