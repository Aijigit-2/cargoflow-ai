import { Plus } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { Modal } from '@/components/ui/Modal'
import { Pagination } from '@/components/ui/Pagination'
import { SearchInput } from '@/components/ui/SearchInput'
import { Spinner } from '@/components/ui/Spinner'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { useAuth } from '@/features/auth/AuthContext'
import { useCustomers } from '@/features/customers/api'
import { CustomerForm } from '@/features/customers/CustomerForm'
import { useListParams } from '@/hooks/useListParams'

const PAGE_SIZE = 25

export function CustomersPage() {
  const { membership } = useAuth()
  const canEdit = membership?.role === 'OWNER' || membership?.role === 'MANAGER'
  const navigate = useNavigate()
  const list = useListParams()
  const [creating, setCreating] = useState(false)
  const customers = useCustomers({ search: list.search, page: list.page, page_size: PAGE_SIZE })

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Клиенты</h1>
          <p className="mt-1 text-sm text-muted">Отправители и получатели грузов вашей компании.</p>
        </div>
        {canEdit && (
          <Button onClick={() => setCreating(true)}>
            <Plus className="size-4" aria-hidden /> Новый клиент
          </Button>
        )}
      </header>

      <Card>
        <SearchInput
          value={list.search}
          onChange={(search) => list.update({ search })}
          placeholder="Поиск по имени, телефону, email"
        />
        <div className="mt-4">
          {customers.isPending && <Spinner />}
          {customers.isError && <ErrorState message={customers.error.message} onRetry={() => void customers.refetch()} />}
          {customers.data && customers.data.count === 0 && (
            <EmptyState
              title={list.search ? 'Ничего не найдено' : 'Клиентов пока нет'}
              description={list.search ? 'Попробуйте другой запрос.' : 'Добавьте первого клиента, чтобы создавать грузы.'}
            />
          )}
          {customers.data && customers.data.count > 0 && (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-border text-muted">
                    <tr>
                      <th className="py-2 pr-4 font-medium">Клиент</th>
                      <th className="py-2 pr-4 font-medium">Телефон</th>
                      <th className="py-2 pr-4 font-medium">Город</th>
                      <th className="py-2 pr-4 text-right font-medium">Грузов</th>
                      <th className="py-2 font-medium">Статус</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {customers.data.results.map((c) => (
                      <tr key={c.id} className="hover:bg-background">
                        <td className="py-2.5 pr-4">
                          <Link to={`/customers/${c.id}`} className="font-medium text-primary hover:text-primary-hover">
                            {c.name}
                          </Link>
                          {c.company_name && <p className="text-muted">{c.company_name}</p>}
                        </td>
                        <td className="py-2.5 pr-4 whitespace-nowrap">{c.phone}</td>
                        <td className="py-2.5 pr-4">{c.city || '—'}</td>
                        <td className="py-2.5 pr-4 text-right">{c.shipments_count}</td>
                        <td className="py-2.5">
                          <StatusBadge tone={c.is_active ? 'ok' : 'warning'} label={c.is_active ? 'Активен' : 'Неактивен'} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination
                page={list.page}
                pageSize={PAGE_SIZE}
                count={customers.data.count}
                onPageChange={(page) => list.update({ page: String(page) }, false)}
              />
            </>
          )}
        </div>
      </Card>

      <Modal open={creating} title="Новый клиент" onClose={() => setCreating(false)}>
        <CustomerForm onSaved={(c) => navigate(`/customers/${c.id}`)} />
      </Modal>
    </div>
  )
}
