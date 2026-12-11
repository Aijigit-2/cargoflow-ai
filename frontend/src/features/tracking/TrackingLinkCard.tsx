import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { useAuth } from '@/features/auth/AuthContext'

import { useShipmentTrackingLink } from './api'
import { CopyField } from './CopyField'

/** Staff side of the public tracking page: create, copy and revoke the link of one shipment. */
export function TrackingLinkCard({ shipmentId }: { shipmentId: number }) {
  const { membership } = useAuth()
  const canManage = ['OWNER', 'MANAGER', 'DISPATCHER'].includes(membership?.role ?? '')
  const { link, create, revoke } = useShipmentTrackingLink(shipmentId)
  const [confirmRevoke, setConfirmRevoke] = useState(false)
  const error = create.error ?? revoke.error

  return (
    <Card title="Ссылка для отслеживания">
      {link.isPending ? (
        <Spinner />
      ) : link.isError ? (
        <FormAlert message={link.error.message} />
      ) : !link.data.enabled ? (
        <p className="text-sm text-muted">Публичное отслеживание отключено владельцем компании (раздел «Команда»).</p>
      ) : link.data.url ? (
        <div className="space-y-3">
          <p className="text-sm text-muted">
            По ссылке видны только маршрут и статусы. Имена, телефоны, цены и документы не показываются.
          </p>
          <CopyField value={link.data.url} label="Ссылка для клиента" />
          {canManage && (
            <Button variant="ghost" onClick={() => setConfirmRevoke(true)}>
              Отозвать ссылку
            </Button>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          <p className="text-sm text-muted">Ссылки ещё нет. Создайте её и отправьте получателю в WhatsApp или Telegram.</p>
          {canManage && (
            <Button loading={create.isPending} onClick={() => create.mutate()}>
              Создать ссылку
            </Button>
          )}
        </div>
      )}
      {error && <div className="mt-3"><FormAlert message={error.message} /></div>}
      <ConfirmDialog
        open={confirmRevoke}
        title="Отозвать ссылку?"
        description="Старая ссылка сразу перестанет работать. Новую можно создать в любой момент."
        confirmLabel="Отозвать"
        loading={revoke.isPending}
        onCancel={() => setConfirmRevoke(false)}
        onConfirm={() => revoke.mutate(undefined, { onSettled: () => setConfirmRevoke(false) })}
      />
    </Card>
  )
}
