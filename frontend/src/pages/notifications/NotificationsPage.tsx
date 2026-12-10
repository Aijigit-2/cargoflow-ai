import { useState } from 'react'
import { useNavigate } from 'react-router'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Pagination } from '@/components/ui/Pagination'
import { Spinner } from '@/components/ui/Spinner'
import { useEmailPreference, useMarkRead, useNotifications } from '@/features/notifications/api'
import type { AppNotification } from '@/types/notifications'
import { formatDateTime } from '@/utils/format'

const deliveryTone: Record<string, string> = {
  SENT: 'text-success',
  PENDING: 'text-muted',
  FAILED: 'text-danger',
  SKIPPED: 'text-muted',
}

function EmailSetting() {
  const { pref, update } = useEmailPreference()
  if (pref.isPending) return <Spinner />
  if (pref.isError) return <FormAlert message={pref.error.message} />
  return (
    <label className="flex items-start gap-3 text-sm">
      <input type="checkbox" className="mt-1" checked={pref.data.email_enabled} disabled={update.isPending} onChange={(e) => update.mutate(e.target.checked)} />
      <span>
        <span className="font-medium">Дублировать на email</span>
        <span className="block text-muted">Уведомления в приложении приходят всегда.</span>
      </span>
    </label>
  )
}

/** Notification center for staff and clients alike: each user sees only what was sent to them. */
export function NotificationsPage() {
  const [onlyUnread, setOnlyUnread] = useState(false)
  const [page, setPage] = useState(1)
  const list = useNotifications(onlyUnread, page)
  const mark = useMarkRead()
  const navigate = useNavigate()

  const open = (n: AppNotification) => {
    if (!n.read_at) mark.one.mutate(n.id)
    if (n.link) navigate(n.link)
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Уведомления</h1>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-sm text-muted">
            <input type="checkbox" checked={onlyUnread} onChange={(e) => { setOnlyUnread(e.target.checked); setPage(1) }} />
            Только непрочитанные
          </label>
          <Button variant="secondary" loading={mark.all.isPending} onClick={() => mark.all.mutate()}>
            Прочитать все
          </Button>
        </div>
      </header>
      <Card>
        {list.isPending ? (
          <Spinner />
        ) : list.isError ? (
          <ErrorState message={list.error.message} onRetry={() => void list.refetch()} />
        ) : list.data.count === 0 ? (
          <EmptyState title={onlyUnread ? 'Непрочитанных нет' : 'Уведомлений пока нет'} description="Здесь появятся изменения статусов ваших грузов." />
        ) : (
          <>
            <ul className="divide-y divide-border">
              {list.data.results.map((n) => (
                <li key={n.id}>
                  <button type="button" onClick={() => open(n)} className="flex w-full gap-3 py-3 text-left hover:bg-background">
                    <span className={`mt-1.5 size-2 shrink-0 rounded-full ${n.read_at ? 'bg-transparent' : 'bg-primary'}`} aria-label={n.read_at ? undefined : 'Не прочитано'} />
                    <span className="min-w-0 flex-1">
                      <span className="flex flex-wrap items-baseline justify-between gap-2">
                        <span className={`text-sm ${n.read_at ? '' : 'font-semibold'}`}>{n.title}</span>
                        <span className="text-xs text-muted">{formatDateTime(n.created_at)}</span>
                      </span>
                      <span className="mt-0.5 block text-sm text-muted">{n.body}</span>
                      {n.deliveries.map((d) => (
                        <span key={d.channel} className={`mt-1 block text-xs ${deliveryTone[d.status] ?? 'text-muted'}`}>
                          Email: {d.status_label.toLowerCase()}
                          {d.status === 'FAILED' && ` после ${d.attempts} попыток`}
                        </span>
                      ))}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            <Pagination page={page} pageSize={20} count={list.data.count} onPageChange={setPage} />
          </>
        )}
      </Card>
      <Card title="Настройки уведомлений">
        <EmailSetting />
      </Card>
    </div>
  )
}
