import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { Modal } from '@/components/ui/Modal'
import { actionsWithReason, type Trip, type TripAction, tripActionLabels } from '@/types/trips'

import { useTripAction } from './api'

const primary: TripAction[] = ['DEPART', 'ARRIVE', 'COMPLETED']
const destructive: TripAction[] = ['CANCEL']

export function TripActionsPanel({ trip }: { trip: Trip }) {
  const run = useTripAction(trip.id)
  const [pending, setPending] = useState<TripAction | null>(null)
  const [comment, setComment] = useState('')

  if (trip.allowed_actions.length === 0) return <p className="text-sm text-muted">Рейс закрыт, действий нет.</p>

  const confirm = () => {
    if (!pending) return
    run.mutate({ action: pending, comment }, { onSuccess: () => { setPending(null); setComment('') } })
  }
  const needsReason = pending !== null && actionsWithReason.includes(pending)

  return (
    <div className="space-y-3">
      {run.isError && !pending && <FormAlert message={run.error.message} />}
      <div className="flex flex-col gap-2">
        {trip.allowed_actions.map((action) => (
          <Button
            key={action}
            variant={destructive.includes(action) ? 'ghost' : primary.includes(action) ? 'primary' : 'secondary'}
            onClick={() => {
              run.reset()
              setPending(action)
            }}
          >
            {tripActionLabels[action]}
          </Button>
        ))}
      </div>
      <Modal open={pending !== null} title={pending ? tripActionLabels[pending] : ''} onClose={() => setPending(null)}>
        <div className="space-y-3">
          {run.isError && <FormAlert message={run.error.message} />}
          {pending === 'DEPART' && (
            <p className="text-sm">Все грузы рейса получат статус «В пути» и будут сняты с ячеек склада.</p>
          )}
          {pending === 'ARRIVE' && <p className="text-sm">Грузы рейса получат статус «Прибыл в пункт назначения».</p>}
          {pending === 'CANCEL' && <p className="text-sm">Грузы вернутся в статус «Готов к отправке».</p>}
          <TextField
            label={needsReason ? 'Причина' : 'Комментарий (необязательно)'}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            maxLength={500}
          />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setPending(null)}>
              Назад
            </Button>
            <Button
              variant={pending && destructive.includes(pending) ? 'danger' : 'primary'}
              loading={run.isPending}
              disabled={needsReason && !comment.trim()}
              onClick={confirm}
            >
              Подтвердить
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
