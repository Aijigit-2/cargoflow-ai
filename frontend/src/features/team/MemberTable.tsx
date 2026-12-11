import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { useAuth } from '@/features/auth/AuthContext'
import { roleLabels, type StaffRole, staffRoles } from '@/types/auth'

import { type Member, useMembers, useUpdateMember } from './api'

export function MemberTable({ canManage }: { canManage: boolean }) {
  const { user } = useAuth()
  const members = useMembers()
  const update = useUpdateMember()
  const [toDeactivate, setToDeactivate] = useState<Member | null>(null)

  if (members.isPending) return <Spinner />
  if (members.isError) return <ErrorState message={members.error.message} onRetry={() => void members.refetch()} />

  return (
    <div className="space-y-3">
      {update.isError && <FormAlert message={update.error.message} />}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border text-muted">
            <tr>
              <th className="py-2 pr-4 font-medium">Сотрудник</th>
              <th className="py-2 pr-4 font-medium">Роль</th>
              <th className="py-2 pr-4 font-medium">Статус</th>
              {canManage && <th className="py-2 font-medium" aria-label="Действия" />}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {members.data.results.map((member) => {
              const isSelf = member.email === user?.email
              const editable = canManage && !isSelf
              return (
                <tr key={member.id}>
                  <td className="py-3 pr-4">
                    <p className="font-medium">{member.full_name || '—'}</p>
                    <p className="text-muted">{member.email}</p>
                  </td>
                  <td className="py-3 pr-4">
                    {editable && member.is_active ? (
                      <select
                        aria-label={`Роль ${member.email}`}
                        value={member.role}
                        disabled={update.isPending}
                        onChange={(e) => update.mutate({ id: member.id, role: e.target.value as StaffRole })}
                        className="rounded-md border border-border bg-surface px-2 py-1"
                      >
                        {staffRoles.map((role) => (
                          <option key={role} value={role}>
                            {roleLabels[role]}
                          </option>
                        ))}
                      </select>
                    ) : (
                      roleLabels[member.role]
                    )}
                  </td>
                  <td className="py-3 pr-4">
                    <StatusBadge tone={member.is_active ? 'ok' : 'warning'} label={member.is_active ? 'Активен' : 'Отключён'} />
                  </td>
                  {canManage && (
                    <td className="py-3 text-right">
                      {editable &&
                        (member.is_active ? (
                          <Button variant="ghost" onClick={() => setToDeactivate(member)}>
                            Отключить
                          </Button>
                        ) : (
                          <Button variant="ghost" onClick={() => update.mutate({ id: member.id, is_active: true })}>
                            Включить
                          </Button>
                        ))}
                    </td>
                  )}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <ConfirmDialog
        open={toDeactivate !== null}
        title="Отключить сотрудника?"
        description={`${toDeactivate?.email ?? ''} потеряет доступ к данным компании. Включить можно позже.`}
        confirmLabel="Отключить"
        loading={update.isPending}
        onCancel={() => setToDeactivate(null)}
        onConfirm={() =>
          toDeactivate && update.mutate({ id: toDeactivate.id, is_active: false }, { onSettled: () => setToDeactivate(null) })
        }
      />
    </div>
  )
}
