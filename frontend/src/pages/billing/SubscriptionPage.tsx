import { Check, Minus } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Pagination } from '@/components/ui/Pagination'
import { Spinner } from '@/components/ui/Spinner'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { useInvoices, usePlans, useRequestPlan, useSubscription } from '@/features/billing/api'
import { daysWord, stateLabels, stateTone } from '@/features/billing/labels'
import { UsageMeter } from '@/features/billing/UsageMeter'
import type { Plan, Subscription } from '@/types/billing'
import { formatDate, formatDateTime, formatMoney } from '@/utils/format'

const FEATURES: { key: 'has_ocr' | 'has_analytics' | 'has_client_portal'; label: string }[] = [
  { key: 'has_ocr', label: 'Распознавание документов (OCR)' },
  { key: 'has_analytics', label: 'Аналитика и экспорт CSV' },
  { key: 'has_client_portal', label: 'Кабинет клиента' },
]

function endLabel(s: Subscription): string {
  if (s.status === 'TRIAL') return `Пробный период до ${formatDate(s.ends_at)}`
  if (s.status === 'ACTIVE') return `Оплачено до ${formatDate(s.ends_at)}`
  if (s.status === 'GRACE') return `Льготный период до ${formatDate(s.ends_at)}`
  return 'Создание новых данных недоступно, просмотр — доступен'
}

function PlanCard({ plan, current, requested, onRequest, pending }: { plan: Plan; current: boolean; requested: boolean; onRequest: () => void; pending: boolean }) {
  return (
    <div className={`flex flex-col rounded-card border p-5 ${current ? 'border-primary' : 'border-border'} bg-surface`}>
      <div className="flex items-center justify-between">
        <h3 className="font-semibold">{plan.name}</h3>
        {current && <span className="text-xs font-medium text-primary">Текущий</span>}
      </div>
      <p className="mt-2 text-2xl font-semibold tabular-nums">
        {formatMoney(plan.price_month, plan.currency)}
        <span className="text-sm font-normal text-muted"> / мес.</span>
      </p>
      <ul className="mt-4 flex-1 space-y-1.5 text-sm">
        <li>До {plan.max_staff} сотрудников</li>
        <li>До {plan.max_shipments_month.toLocaleString('ru-RU')} грузов в месяц</li>
        {FEATURES.map((f) => (
          <li key={f.key} className={`flex items-center gap-2 ${plan[f.key] ? '' : 'text-muted'}`}>
            {plan[f.key] ? <Check className="size-4 text-success" aria-label="есть" /> : <Minus className="size-4" aria-label="нет" />}
            {f.label}
          </li>
        ))}
      </ul>
      <Button className="mt-5" variant={requested ? 'secondary' : 'primary'} disabled={requested} loading={pending} onClick={onRequest}>
        {requested ? 'Запрос отправлен' : current ? 'Продлить' : 'Перейти на тариф'}
      </Button>
    </div>
  )
}

function Invoices() {
  const [page, setPage] = useState(1)
  const invoices = useInvoices(page)
  if (invoices.isPending) return <Spinner />
  if (invoices.isError) return <ErrorState message={invoices.error.message} onRetry={() => void invoices.refetch()} />
  if (invoices.data.results.length === 0) return <EmptyState title="Оплат пока нет" description="Счёт появится после первой оплаты." />
  return (
    <>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-muted">
            <tr>
              <th className="py-2 pr-4 font-medium">Счёт</th>
              <th className="py-2 pr-4 font-medium">Тариф</th>
              <th className="py-2 pr-4 font-medium">Период</th>
              <th className="py-2 pr-4 text-right font-medium">Сумма</th>
              <th className="py-2 pr-4 font-medium">Платёж</th>
              <th className="py-2 font-medium">Статус</th>
            </tr>
          </thead>
          <tbody>
            {invoices.data.results.map((inv) => (
              <tr key={inv.id} className="border-t border-border">
                <td className="py-2 pr-4 font-mono">{inv.number}</td>
                <td className="py-2 pr-4">{inv.plan_name}</td>
                <td className="py-2 pr-4">{formatDate(inv.period_start)} — {formatDate(inv.period_end)}</td>
                <td className="py-2 pr-4 text-right tabular-nums">{formatMoney(inv.amount, inv.currency)}</td>
                <td className="py-2 pr-4">{inv.payment_reference}</td>
                <td className="py-2">
                  <StatusBadge tone={inv.status === 'PAID' ? 'ok' : 'error'} label={inv.status === 'PAID' ? 'Оплачен' : 'Аннулирован'} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pagination page={page} pageSize={25} count={invoices.data.count} onPageChange={setPage} />
    </>
  )
}

/** Owner's view of the plan. Payment is manual: a request goes to the platform team, who activate after payment. */
export function SubscriptionPage() {
  const subscription = useSubscription()
  const plans = usePlans()
  const request = useRequestPlan()

  if (subscription.isPending || plans.isPending) return <Spinner />
  if (subscription.isError) return <ErrorState message={subscription.error.message} onRetry={() => void subscription.refetch()} />
  if (plans.isError) return <ErrorState message={plans.error.message} onRetry={() => void plans.refetch()} />
  const s = subscription.data

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <h1 className="text-2xl font-semibold">Подписка</h1>
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-sm text-muted">Текущий тариф</p>
            <p className="mt-1 text-xl font-semibold">{s.plan.name}</p>
            <p className="mt-1 text-sm text-muted">{endLabel(s)}</p>
          </div>
          <div className="text-right">
            <StatusBadge tone={stateTone[s.status]} label={stateLabels[s.status]} />
            {s.days_left !== null && (
              <p className="mt-2 text-sm text-muted">
                Осталось {s.days_left} {daysWord(s.days_left)}
              </p>
            )}
          </div>
        </div>
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <UsageMeter label="Грузы в этом месяце" used={s.usage.shipments_this_month} limit={s.plan.max_shipments_month} />
          <UsageMeter label="Сотрудники (с приглашениями)" used={s.usage.staff_seats} limit={s.plan.max_staff} />
        </div>
      </Card>

      {s.requested_plan && (
        <FormAlert
          tone="success"
          message={`Запрос на тариф ${s.requested_plan.name} отправлен ${formatDateTime(s.requested_at)}. Мы свяжемся с вами для оплаты; тариф включится после её получения.`}
        />
      )}
      {request.isError && <FormAlert message={request.error.message} />}

      <section>
        <h2 className="mb-1 text-lg font-semibold">Тарифы</h2>
        <p className="mb-4 text-sm text-muted">Оплата — банковским переводом по счёту. Онлайн-оплата картой пока не подключена.</p>
        <div className="grid gap-4 md:grid-cols-3">
          {plans.data.map((plan) => (
            <PlanCard
              key={plan.code}
              plan={plan}
              current={plan.code === s.plan.code && s.status !== 'TRIAL'}
              requested={s.requested_plan?.code === plan.code}
              pending={request.isPending && request.variables === plan.code}
              onRequest={() => request.mutate(plan.code)}
            />
          ))}
        </div>
      </section>

      <Card title="История оплат">
        <Invoices />
      </Card>
    </div>
  )
}
