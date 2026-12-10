import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { useFeature } from '@/features/billing/api'
import { formatDate } from '@/utils/format'
import { applyApiErrors } from '@/utils/formErrors'

import { usePortalAccess } from './api'
import { CopyField } from './CopyField'

const schema = z.object({ email: z.email('Введите корректный email') })
type Values = z.infer<typeof schema>

/** Who of this customer can sign in to the client portal (OWNER/MANAGER only). */
export function PortalAccessCard({ customerId, customerActive }: { customerId: number; customerActive: boolean }) {
  const { access, invite, revokeMember, revokeInvitation } = usePortalAccess(customerId)
  const portalInPlan = useFeature('has_client_portal')
  const [message, setMessage] = useState<{ tone: 'error' | 'success'; text: string } | null>(null)
  const [revoking, setRevoking] = useState<{ kind: 'member' | 'invitation'; id: number; email: string } | null>(null)
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema) })

  const onSubmit = handleSubmit(async ({ email }) => {
    setMessage(null)
    try {
      await invite.mutateAsync(email)
      reset({ email: '' })
      setMessage({ tone: 'success', text: `Приглашение отправлено на ${email}. Ссылку можно скопировать ниже.` })
    } catch (error) {
      const general = applyApiErrors(error, ['email'], setError)
      if (general) setMessage({ tone: 'error', text: general })
    }
  })

  const confirmRevoke = () => {
    if (!revoking) return
    const mutation = revoking.kind === 'member' ? revokeMember : revokeInvitation
    mutation.mutate(revoking.id, { onSettled: () => setRevoking(null) })
  }

  const active = access.data?.members.filter((m) => m.is_active) ?? []

  return (
    <Card title="Личный кабинет клиента">
      <p className="mb-3 text-sm text-muted">
        Клиент увидит только свои грузы, их статусы и документы, которые вы откроете для него.
      </p>
      {portalInPlan === false ? (
        <p className="text-sm text-muted">Кабинет клиента не входит в текущий тариф. Его включают тарифы Business и Pro.</p>
      ) : customerActive ? (
        <form onSubmit={onSubmit} noValidate className="grid gap-3 sm:grid-cols-[1fr_auto] sm:items-start">
          <TextField label="Email клиента" type="email" {...register('email')} error={errors.email?.message} />
          <Button type="submit" loading={invite.isPending} className="sm:mt-6">
            Пригласить
          </Button>
        </form>
      ) : (
        <p className="text-sm text-muted">Клиент неактивен — сначала активируйте его.</p>
      )}
      {message && <div className="mt-3"><FormAlert tone={message.tone} message={message.text} /></div>}

      {access.isPending ? (
        <Spinner />
      ) : access.isError ? (
        <FormAlert message={access.error.message} />
      ) : (
        <div className="mt-4 space-y-4">
          {active.length > 0 && (
            <ul className="divide-y divide-border text-sm">
              {active.map((m) => (
                <li key={m.id} className="flex items-center justify-between gap-3 py-2">
                  <span className="truncate">
                    {m.full_name || m.email} <span className="text-muted">· {m.email}</span>
                  </span>
                  <Button variant="ghost" onClick={() => setRevoking({ kind: 'member', id: m.id, email: m.email })}>
                    Закрыть доступ
                  </Button>
                </li>
              ))}
            </ul>
          )}
          {access.data.invitations.map((inv) => (
            <div key={inv.id} className="space-y-2 rounded-md border border-border p-3">
              <div className="flex items-center justify-between gap-3 text-sm">
                <span className="truncate">
                  Приглашение для {inv.email} <span className="text-muted">· до {formatDate(inv.expires_at)}</span>
                </span>
                <Button variant="ghost" onClick={() => setRevoking({ kind: 'invitation', id: inv.id, email: inv.email })}>
                  Отменить
                </Button>
              </div>
              <CopyField value={inv.invite_url} label={`Ссылка-приглашение для ${inv.email}`} />
            </div>
          ))}
          {active.length === 0 && access.data.invitations.length === 0 && (
            <p className="text-sm text-muted">Доступа к кабинету пока ни у кого нет.</p>
          )}
        </div>
      )}
      <ConfirmDialog
        open={revoking !== null}
        title={revoking?.kind === 'member' ? 'Закрыть доступ к кабинету?' : 'Отменить приглашение?'}
        description={`${revoking?.email ?? ''} больше не сможет открыть кабинет клиента.`}
        confirmLabel={revoking?.kind === 'member' ? 'Закрыть доступ' : 'Отменить приглашение'}
        loading={revokeMember.isPending || revokeInvitation.isPending}
        onCancel={() => setRevoking(null)}
        onConfirm={confirmRevoke}
      />
    </Card>
  )
}
