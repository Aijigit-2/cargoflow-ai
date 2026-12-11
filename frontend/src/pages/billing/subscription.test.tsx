import { screen, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { api } from '@/services/api'
import { page } from '@/test/fixtures'
import { makeUser, renderRoute } from '@/test/renderWithProviders'
import type { Invoice, Plan, Subscription } from '@/types/billing'

afterEach(() => vi.restoreAllMocks())

const plan = (code: string, name: string, price: string, full: boolean): Plan => ({
  code,
  name,
  price_month: price,
  currency: 'KGS',
  max_staff: full ? 10 : 3,
  max_shipments_month: full ? 1500 : 300,
  has_ocr: full,
  has_analytics: full,
  has_client_portal: full,
})
const starter = plan('starter', 'Starter', '2990.00', false)
const business = plan('business', 'Business', '5990.00', true)

const subscription = (overrides: Partial<Subscription> = {}): Subscription => ({
  plan: business,
  status: 'TRIAL',
  is_working: true,
  ends_at: '2026-12-24T10:00:00Z',
  days_left: 13,
  requested_plan: null,
  requested_at: null,
  usage: { shipments_this_month: 120, staff_seats: 2 },
  ...overrides,
})

const invoice: Invoice = {
  id: 1,
  number: 'CF-1-00001',
  plan_name: 'Business',
  period_start: '2026-11-10T10:00:00Z',
  period_end: '2026-12-10T10:00:00Z',
  amount: '5990.00',
  currency: 'KGS',
  status: 'PAID',
  paid_at: '2026-11-10T10:00:00Z',
  payment_reference: 'Перевод 15',
}

function mockApi(sub: Subscription) {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/billing/subscription/') return { data: sub }
    if (url === '/billing/plans/') return { data: [starter, business] }
    if (url === '/billing/invoices/') return page([invoice])
    if (url === '/notifications/unread-count/') return { data: { unread: 0 } }
    if (url === '/analytics/dashboard/') throw new Error('not needed')
    throw new Error(url)
  })
}

test('owner sees plan, usage, billing history and can request a plan', async () => {
  mockApi(subscription())
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: subscription({ requested_plan: starter, requested_at: '2026-12-10T10:00:00Z' }) })
  renderRoute('/subscription', makeUser('OWNER'))

  expect(await screen.findByRole('heading', { name: 'Подписка' })).toBeInTheDocument()
  expect(screen.getByText('Пробный период')).toBeInTheDocument()
  expect(screen.getByRole('meter', { name: 'Грузы в этом месяце' })).toHaveAttribute('aria-valuenow', '120')
  expect(await screen.findByText('CF-1-00001')).toBeInTheDocument()

  const starterCard = screen.getByRole('heading', { name: 'Starter' }).closest('div')!.parentElement!
  await userEvent.click(within(starterCard).getByRole('button', { name: 'Перейти на тариф' }))
  expect(post).toHaveBeenCalledWith('/billing/request-change/', { plan: 'starter' })
})

test('plan without OCR and analytics hides them from the menu', async () => {
  mockApi(subscription({ plan: starter, status: 'ACTIVE', days_left: 20 }))
  renderRoute('/subscription', makeUser('OWNER'))
  await screen.findByRole('heading', { name: 'Подписка' })
  const nav = screen.getByRole('navigation')
  expect(within(nav).queryByRole('link', { name: /Документы/ })).not.toBeInTheDocument()
  expect(within(nav).queryByRole('link', { name: /Аналитика/ })).not.toBeInTheDocument()
  expect(within(nav).getByRole('link', { name: /Подписка/ })).toBeInTheDocument()
})

test('expired subscription shows a banner to every employee', async () => {
  mockApi(subscription({ status: 'EXPIRED', is_working: false, days_left: null }))
  renderRoute('/notifications', makeUser('MANAGER'))
  expect(await screen.findByRole('status')).toHaveTextContent('Подписка не активна')
  expect(screen.getByText('Обратитесь к владельцу компании.')).toBeInTheDocument()
})

test('subscription page is for the owner only', async () => {
  mockApi(subscription())
  renderRoute('/subscription', makeUser('MANAGER'))
  expect(await screen.findByRole('navigation')).toBeInTheDocument()
  expect(screen.queryByRole('heading', { name: 'Подписка' })).not.toBeInTheDocument()
})
