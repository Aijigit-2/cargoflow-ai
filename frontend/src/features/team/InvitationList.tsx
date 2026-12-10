import { Copy } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { roleLabels } from '@/types/auth'
import { formatDateTime } from '@/utils/format'

import { type Invitation, useOpenInvitations, useRevokeInvitation } from './api'

export function InvitationList() {
  const invitations = useOpenInvitations(true)
  const revoke = useRevokeInvitation()
  const [toRevoke, setToRevoke] = useState<Invitation | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  if (invitations.isPending) return <Spinner />
  if (invitations.isError) return <ErrorState message={invitations.error.message} onRetry={() => void invitations.refetch()} />
  if (invitations.data.results.length === 0) return <p className="text-sm text-muted">Открытых приглашений нет.</p>

  const copy = async (url: string) => {
    try {
      await navigator.clipboard.writeText(url)
      setNotice('Ссылка скопирована.')
    } catch {
      setNotice(`Скопируйте ссылку вручную: ${url}`)
    }
  }

  return (
    <div className="space-y-3">
      {notice && <FormAlert tone="success" message={notice} />}
      {revoke.isError && <FormAlert message={revoke.error.message} />}
      <ul className="divide-y divide-border">
        {invitations.data.results.map((invitation) => (
          <li key={invitation.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
            <div>
              <p className="font-medium">{invitation.email}</p>
              <p className="text-muted">
                {roleLabels[invitation.role]} · действует до {formatDateTime(invitation.expires_at)}
              </p>
            </div>
            <div className="flex gap-2">
              {invitation.invite_url && (
                <Button variant="secondary" onClick={() => void copy(invitation.invite_url!)}>
                  <Copy className="size-4" aria-hidden /> Ссылка
                </Button>
              )}
              <Button variant="ghost" onClick={() => setToRevoke(invitation)}>
                Отозвать
              </Button>
            </div>
          </li>
        ))}
      </ul>
      <ConfirmDialog
        open={toRevoke !== null}
        title="Отозвать приглашение?"
        description={`Ссылка для ${toRevoke?.email ?? ''} перестанет работать.`}
        confirmLabel="Отозвать"
        loading={revoke.isPending}
        onCancel={() => setToRevoke(null)}
        onConfirm={() => toRevoke && revoke.mutate(toRevoke.id, { onSettled: () => setToRevoke(null) })}
      />
    </div>
  )
}
