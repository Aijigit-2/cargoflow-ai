import { Pencil, Plus } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Modal } from '@/components/ui/Modal'
import { Spinner } from '@/components/ui/Spinner'
import { useAuth } from '@/features/auth/AuthContext'
import { useCustomer, useDeleteCustomer, useSaveCustomer } from '@/features/customers/api'
import { CustomerForm } from '@/features/customers/CustomerForm'
import { ShipmentTable } from '@/features/shipments/ShipmentTable'
import { PortalAccessCard } from '@/features/tracking/PortalAccessCard'

export function CustomerDetailPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const { membership } = useAuth()
  const canEdit = membership?.role === 'OWNER' || membership?.role === 'MANAGER'
  const customer = useCustomer(id)
  const save = useSaveCustomer()
  const remove = useDeleteCustomer()
  const [editing, setEditing] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)

  if (customer.isPending) return <Spinner />
  if (customer.isError) return <ErrorState message={customer.error.message} onRetry={() => void customer.refetch()} />
  const c = customer.data

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link to="/customers" className="text-sm text-muted hover:text-text">
            ← Клиенты
          </Link>
          <h1 className="mt-1 text-2xl font-semibold">{c.name}</h1>
          {c.company_name && <p className="text-sm text-muted">{c.company_name}</p>}
        </div>
        <div className="flex flex-wrap gap-2">
          {canEdit && (
            <Link
              to={`/shipments/new?customer=${c.id}`}
              className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover"
            >
              <Plus className="size-4" aria-hidden /> Новый груз
            </Link>
          )}
          {canEdit && (
            <Button variant="secondary" onClick={() => setEditing(true)}>
              <Pencil className="size-4" aria-hidden /> Изменить
            </Button>
          )}
          {canEdit && (
            <Button variant="secondary" loading={save.isPending} onClick={() => save.mutate({ id: c.id, is_active: !c.is_active })}>
              {c.is_active ? 'Сделать неактивным' : 'Активировать'}
            </Button>
          )}
          {canEdit && c.shipments_count === 0 && (
            <Button variant="ghost" onClick={() => setConfirmDelete(true)}>
              Удалить
            </Button>
          )}
        </div>
      </header>

      {(save.isError || remove.isError) && <FormAlert message={(save.error ?? remove.error)?.message} />}

      <Card title="Контакты">
        <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-3">
          <Info label="Телефон" value={c.phone} />
          <Info label="Email" value={c.email} />
          <Info label="Город" value={[c.city, c.country].filter(Boolean).join(', ')} />
          <Info label="Адрес" value={c.address} />
          <Info label="Статус" value={c.is_active ? 'Активен' : 'Неактивен'} />
          <Info label="Заметки" value={c.notes} />
        </dl>
      </Card>

      {canEdit && <PortalAccessCard customerId={c.id} customerActive={c.is_active} />}

      <Card title={`Грузы клиента (${c.shipments_count})`}>
        <ShipmentTable query={{ customer: c.id, page_size: 10 }} emptyText="У клиента ещё нет грузов." />
      </Card>

      <Modal open={editing} title="Изменить клиента" onClose={() => setEditing(false)}>
        <CustomerForm customer={c} onSaved={() => setEditing(false)} />
      </Modal>
      <ConfirmDialog
        open={confirmDelete}
        title="Удалить клиента?"
        description="Клиент будет удалён без возможности восстановления."
        confirmLabel="Удалить"
        loading={remove.isPending}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={() => remove.mutate(c.id, { onSuccess: () => navigate('/customers', { replace: true }), onSettled: () => setConfirmDelete(false) })}
      />
    </div>
  )
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-muted">{label}</dt>
      <dd className="mt-0.5 break-words">{value || '—'}</dd>
    </div>
  )
}
