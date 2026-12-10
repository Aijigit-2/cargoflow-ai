import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { FormAlert } from '@/components/ui/FormAlert'
import { type Shipment, type ShipmentStatus, statusLabels } from '@/types/shipments'

import { useChangeStatus } from './api'

const NEEDS_REASON: ShipmentStatus[] = ['EXCEPTION', 'CANCELLED']

export function StatusPanel({ shipment }: { shipment: Shipment }) {
  const change = useChangeStatus(shipment.id)
  const [target, setTarget] = useState<ShipmentStatus | ''>('')
  const [comment, setComment] = useState('')
  const [notice, setNotice] = useState<string | null>(null)
  const needsReason = target !== '' && NEEDS_REASON.includes(target)

  if (shipment.allowed_transitions.length === 0) {
    const reason =
      shipment.status === 'DELIVERED' || shipment.status === 'CANCELLED'
        ? 'Груз закрыт — статус больше не меняется.'
        : shipment.status === 'READY_FOR_DISPATCH' || shipment.status === 'ASSIGNED_TO_TRIP' || shipment.status === 'IN_TRANSIT'
          ? 'Следующий шаг выполняется через рейс.'
          : 'Для вашей роли нет доступных действий.'
    return <p className="text-sm text-muted">{reason}</p>
  }

  const submit = () => {
    if (!target) return
    setNotice(null)
    change.mutate(
      { status: target, comment },
      {
        onSuccess: () => {
          setNotice(`Статус изменён: ${statusLabels[target]}.`)
          setTarget('')
          setComment('')
        },
      },
    )
  }

  return (
    <div className="space-y-3">
      {notice && <FormAlert tone="success" message={notice} />}
      {change.isError && <FormAlert message={change.error.message} />}
      <div className="flex flex-wrap gap-2" role="group" aria-label="Новый статус">
        {shipment.allowed_transitions.map((s) => (
          <button
            key={s}
            type="button"
            aria-pressed={target === s}
            onClick={() => setTarget(s)}
            className={`rounded-md border px-3 py-1.5 text-sm ${
              target === s ? 'border-primary bg-primary/10 text-primary' : 'border-border hover:bg-background'
            }`}
          >
            {statusLabels[s]}
          </button>
        ))}
      </div>
      {target && (
        <>
          <label className="block text-sm">
            <span className="mb-1 block font-medium">{needsReason ? 'Причина (обязательно)' : 'Комментарий'}</span>
            <input
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              maxLength={500}
              className="w-full rounded-md border border-border px-3 py-2"
            />
          </label>
          <Button loading={change.isPending} disabled={needsReason && !comment.trim()} onClick={submit}>
            Перевести в «{statusLabels[target]}»
          </Button>
        </>
      )}
    </div>
  )
}
