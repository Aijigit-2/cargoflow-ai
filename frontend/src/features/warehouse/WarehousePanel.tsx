import { AlertTriangle, Camera, MapPin, Move, PackageCheck, Ruler } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { Modal } from '@/components/ui/Modal'
import { useAuth } from '@/features/auth/AuthContext'
import type { Shipment, ShipmentStatus } from '@/types/shipments'
import { formatDateTime } from '@/utils/format'

import { DamageForm, MeasureForm, MoveForm, PhotoForm, ReceiveForm } from './WarehouseForms'

type Operation = 'receive' | 'move' | 'measure' | 'damage' | 'photo'

const RECEIVABLE: ShipmentStatus[] = ['CREATED', 'ARRIVED_AT_DESTINATION']
const ON_SITE: ShipmentStatus[] = ['RECEIVED', 'IN_WAREHOUSE', 'READY_FOR_DISPATCH']
const CLOSED: ShipmentStatus[] = ['DELIVERED', 'CANCELLED']

const titles: Record<Operation, string> = {
  receive: 'Приём на склад',
  move: 'Переместить в другую ячейку',
  measure: 'Замер',
  damage: 'Повреждение',
  photo: 'Фото груза',
}

/** Warehouse state of a shipment and the operations available to the current role. */
export function WarehousePanel({ shipment }: { shipment: Shipment }) {
  const { membership } = useAuth()
  const canOperate = ['OWNER', 'MANAGER', 'WAREHOUSE'].includes(membership?.role ?? '')
  const [operation, setOperation] = useState<Operation | null>(null)
  const close = () => setOperation(null)
  const { status } = shipment
  const onSite = ON_SITE.includes(status)

  const buttons: { op: Operation; label: string; icon: typeof MapPin; show: boolean }[] = [
    { op: 'receive', label: 'Принять на склад', icon: PackageCheck, show: RECEIVABLE.includes(status) },
    { op: 'move', label: 'Переместить', icon: Move, show: onSite },
    { op: 'measure', label: 'Замер', icon: Ruler, show: (onSite || status === 'CREATED') && !shipment.has_packages },
    { op: 'damage', label: 'Повреждение', icon: AlertTriangle, show: !CLOSED.includes(status) },
    { op: 'photo', label: 'Фото', icon: Camera, show: !CLOSED.includes(status) },
  ]

  return (
    <div className="space-y-3 text-sm">
      <dl className="grid grid-cols-2 gap-3">
        <div>
          <dt className="text-muted">Ячейка</dt>
          <dd className="mt-0.5 font-mono font-medium">{shipment.location_code ?? '—'}</dd>
        </div>
        <div>
          <dt className="text-muted">Принят</dt>
          <dd className="mt-0.5">{formatDateTime(shipment.received_at)}</dd>
        </div>
      </dl>
      {shipment.damage_reported && (
        <p className="flex items-center gap-2 rounded-md bg-danger/5 px-3 py-2 text-danger">
          <AlertTriangle className="size-4" aria-hidden /> Зафиксировано повреждение
        </p>
      )}
      {canOperate && (
        <div className="flex flex-wrap gap-2">
          {buttons
            .filter((b) => b.show)
            .map(({ op, label, icon: Icon }) => (
              <Button key={op} variant={op === 'receive' ? 'primary' : 'secondary'} onClick={() => setOperation(op)}>
                <Icon className="size-4" aria-hidden /> {label}
              </Button>
            ))}
        </div>
      )}
      <Modal open={operation !== null} title={operation ? titles[operation] : ''} onClose={close}>
        {operation === 'receive' && <ReceiveForm shipmentId={shipment.id} hasPackages={shipment.has_packages} onDone={close} />}
        {operation === 'move' && <MoveForm shipmentId={shipment.id} onDone={close} />}
        {operation === 'measure' && <MeasureForm shipmentId={shipment.id} onDone={close} />}
        {operation === 'damage' && <DamageForm shipmentId={shipment.id} onDone={close} />}
        {operation === 'photo' && <PhotoForm shipmentId={shipment.id} onDone={close} />}
      </Modal>
    </div>
  )
}
