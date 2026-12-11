import { screen, waitFor, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { api } from '@/services/api'
import * as download from '@/services/download'
import { page } from '@/test/fixtures'
import { makeUser, renderRoute } from '@/test/renderWithProviders'
import type { Dashboard, Report } from '@/types/analytics'
import type { AppNotification } from '@/types/notifications'

afterEach(() => vi.restoreAllMocks())

const dashboard: Dashboard = {
  period: { date_from: '2026-12-04', date_to: '2026-12-10' },
  kpi: { created: 12, delivered: 5, in_warehouse: 4, awaiting_dispatch: 3, on_the_way: 2, exceptions: 1, active_trips: 2, overdue: 1 },
  series: [
    { date: '2026-12-09', created: 4, delivered: 2 },
    { date: '2026-12-10', created: 8, delivered: 3 },
  ],
  recent_activity: [
    { shipment_id: 42, internal_number: 'S-000042', to_status: 'EXCEPTION', to_status_label: 'Проблема', user_name: 'Айбек', created_at: '2026-12-10T09:00:00Z' },
  ],
  alerts: {
    overdue: [{ id: 41, internal_number: 'S-000041', destination_city: 'Алматы', planned_delivery_date: '2026-12-08', status: 'IN_TRANSIT' }],
    exceptions: [{ id: 42, internal_number: 'S-000042', destination_city: 'Бишкек', status_changed_at: '2026-12-10T09:00:00Z' }],
  },
}

const report: Report = {
  period: { date_from: '2026-11-11', date_to: '2026-12-10' },
  created: 30,
  delivered: 20,
  avg_delivery_hours: 108,
  avg_warehouse_hours: null,
  delivered_late: 2,
  exceptions: 1,
  overdue_now: 3,
  by_destination: [{ destination_country: 'KG', destination_city: 'Бишкек', count: 18 }],
  by_month: [{ month: '2026-12', count: 30 }],
  delivered_price_by_currency: [
    { currency: 'KGS', total: '150000.00', shipments: 15 },
    { currency: 'USD', total: '900.00', shipments: 5 },
  ],
}

test('dashboard shows numbers from the API and sends the chosen period', async () => {
  const get = vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/analytics/dashboard/') return { data: dashboard }
    if (url === '/notifications/unread-count/') return { data: { unread: 0 } }
    throw new Error(url)
  })
  renderRoute('/', makeUser('MANAGER'))

  const kpis = await screen.findByRole('region', { name: 'Показатели' })
  expect(within(kpis).getByText('12')).toBeInTheDocument()
  expect(within(kpis).getByText('Просрочено').closest('div')?.parentElement).toHaveTextContent('1')
  expect(screen.getByText('S-000041')).toBeInTheDocument()
  expect(screen.getAllByText('S-000042')).toHaveLength(2)

  await userEvent.click(screen.getByRole('button', { name: 'Показать таблицей' }))
  expect(screen.getByRole('cell', { name: '10.12.2026' })).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Неделя' }))
  await waitFor(() => expect(get).toHaveBeenLastCalledWith('/analytics/dashboard/', { params: { period: 'week' } }))

  await userEvent.click(screen.getByRole('button', { name: 'Период' }))
  await userEvent.type(screen.getByLabelText('С даты'), '2026-12-01')
  await userEvent.type(screen.getByLabelText('По дату'), '2026-12-05')
  await userEvent.click(screen.getByRole('button', { name: 'Показать' }))
  await waitFor(() =>
    expect(get).toHaveBeenLastCalledWith('/analytics/dashboard/', {
      params: { period: 'custom', date_from: '2026-12-01', date_to: '2026-12-05' },
    }),
  )
})

test('analytics keeps currencies apart and exports CSV for the period', async () => {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/analytics/report/') return { data: report }
    if (url === '/notifications/unread-count/') return { data: { unread: 0 } }
    throw new Error(url)
  })
  const csv = vi.spyOn(download, 'downloadFile').mockResolvedValue()
  renderRoute('/analytics', makeUser('OWNER'))

  expect(await screen.findByText('150 000,00 KGS')).toBeInTheDocument()
  expect(screen.getByText('900,00 USD')).toBeInTheDocument()
  expect(screen.getByText('4,5 дн.')).toBeInTheDocument()
  expect(screen.getByText('—')).toBeInTheDocument() // no warehouse data → no made-up number
  await userEvent.click(screen.getByRole('button', { name: /Грузы в CSV/ }))
  expect(csv).toHaveBeenCalledWith('/analytics/shipments.csv?period=month', 'shipments_2026-11-11_2026-12-10.csv')
})

test('analytics page is closed for the warehouse role', async () => {
  vi.spyOn(api, 'get').mockResolvedValue({ data: { unread: 0 } })
  renderRoute('/analytics', makeUser('WAREHOUSE'))
  expect(await screen.findByText('Недостаточно прав')).toBeInTheDocument()
})

const notification: AppNotification = {
  id: 3,
  event: 'SHIPMENT_EXCEPTION',
  event_label: 'Проблема с грузом',
  title: 'Проблема с грузом',
  body: 'Проблема с грузом S-000042 (CF7K2M9QX4TB): порван мешок',
  link: '/shipments/42',
  organization_name: 'Silk Road Cargo',
  read_at: null,
  created_at: '2026-12-10T09:00:00Z',
  deliveries: [{ channel: 'EMAIL', status: 'FAILED', status_label: 'Ошибка', attempts: 4, sent_at: null }],
}

test('notification bell shows unread count; opening a notification marks it read and follows the link', async () => {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/notifications/unread-count/') return { data: { unread: 1 } }
    if (url === '/notifications/') return page([notification])
    if (url === '/notifications/preferences/') return { data: { email_enabled: true } }
    if (url.startsWith('/shipments/42')) throw new Error('not needed')
    throw new Error(url)
  })
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { unread: 0 } })
  const { router } = renderRoute('/notifications', makeUser('MANAGER'))

  expect(await screen.findByRole('link', { name: 'Уведомления: 1 непрочитанных' })).toBeInTheDocument()
  expect(await screen.findByText(/порван мешок/)).toBeInTheDocument()
  expect(screen.getByText('Email: ошибка после 4 попыток')).toBeInTheDocument()

  await userEvent.click(screen.getByText(/порван мешок/))
  expect(post).toHaveBeenCalledWith('/notifications/3/read/')
  await waitFor(() => expect(router.state.location.pathname).toBe('/shipments/42'))
})
