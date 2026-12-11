import { screen, waitFor, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { AxiosError } from 'axios'

import { api } from '@/services/api'
import { page, shipment } from '@/test/fixtures'
import { makeUser, renderRoute } from '@/test/renderWithProviders'
import type { Trip } from '@/types/trips'

afterEach(() => vi.restoreAllMocks())

const trip: Trip = {
  id: 3,
  number: 'T-000003',
  origin_country: 'KG',
  origin_city: 'Бишкек',
  destination_country: 'KZ',
  destination_city: 'Алматы',
  planned_departure_at: '2026-12-11T03:00:00Z',
  planned_arrival_at: null,
  departed_at: null,
  arrived_at: null,
  vehicle_number: '01KG123ABC',
  driver_name: 'Бакыт',
  status: 'PLANNED',
  status_label: 'Запланирован',
  shipments_count: 0,
  total_weight_kg: null,
  total_volume_m3: null,
  total_pieces: null,
  max_weight_kg: '50.0',
  max_volume_m3: null,
  carrier_name: '',
  trailer_number: '',
  driver_phone: '',
  notes: '',
  allowed_actions: ['LOADING', 'DEPART', 'CANCEL'],
  created_at: '2026-12-10T09:00:00Z',
  updated_at: '2026-12-10T09:00:00Z',
}

const ready = { ...shipment, status: 'READY_FOR_DISPATCH' as const, weight_kg: '42.500' }

function mockGet() {
  return vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/trips/3/') return { data: trip }
    if (url === '/trips/3/shipments/') return { data: [] }
    if (url === '/trips/3/history/') return { data: [] }
    if (url === '/shipments/') return page([ready, { ...ready, id: 43, tracking_number: 'CFSECOND0002', weight_kg: '10' }])
    throw new Error(`unexpected GET ${url}`)
  })
}

test('dispatcher adds ready shipments and sees the capacity warning', async () => {
  const get = mockGet()
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: [] })
  renderRoute('/trips/3', makeUser('DISPATCHER'))

  await userEvent.click(await screen.findByRole('button', { name: /Добавить грузы/ }))
  const dialog = await screen.findByRole('dialog')
  await userEvent.click(await within(dialog).findByLabelText(/CF7K2M9QX4TB/))
  await userEvent.click(within(dialog).getByLabelText(/CFSECOND0002/))
  expect(within(dialog).getByText(/52,5 кг из 50/)).toHaveClass('text-danger')

  const params = get.mock.calls.find(([url]) => url === '/shipments/')?.[1]?.params as Record<string, unknown>
  expect(params.status).toEqual(['READY_FOR_DISPATCH'])

  await userEvent.click(within(dialog).getByRole('button', { name: 'Добавить (2)' }))
  await waitFor(() => expect(post).toHaveBeenCalledWith('/trips/3/shipments/', { shipment_ids: [42, 43] }))
})

test('business rule errors from the API are shown with their own message', async () => {
  mockGet()
  vi.spyOn(api, 'post').mockRejectedValue(
    new AxiosError('400', '400', undefined, undefined, {
      status: 400,
      data: {
        error: {
          code: 'validation_error',
          message: 'Проверьте введённые данные.',
          details: { detail: 'В рейсе нет грузов.' },
          reason: 'empty_trip',
          request_id: 'r',
        },
      },
    } as never),
  )
  renderRoute('/trips/3', makeUser('MANAGER'))
  await userEvent.click(await screen.findByRole('button', { name: 'Отправить рейс' }))
  const dialog = await screen.findByRole('dialog', { name: 'Отправить рейс' })
  await userEvent.click(within(dialog).getByRole('button', { name: 'Подтвердить' }))
  expect(await within(dialog).findByText('В рейсе нет грузов.')).toBeInTheDocument()
})

test('cancelling requires a reason', async () => {
  mockGet()
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { ...trip, status: 'CANCELLED', allowed_actions: [] } })
  renderRoute('/trips/3', makeUser('OWNER'))
  await userEvent.click(await screen.findByRole('button', { name: 'Отменить рейс' }))
  const dialog = await screen.findByRole('dialog', { name: 'Отменить рейс' })
  const confirm = within(dialog).getByRole('button', { name: 'Подтвердить' })
  expect(confirm).toBeDisabled()
  await userEvent.type(within(dialog).getByLabelText('Причина'), 'Машина сломалась')
  await userEvent.click(confirm)
  await waitFor(() => expect(post).toHaveBeenCalledWith('/trips/3/action/', { action: 'CANCEL', comment: 'Машина сломалась' }))
})

test('warehouse role sees the trip read-only', async () => {
  mockGet()
  renderRoute('/trips/3', makeUser('WAREHOUSE'))
  expect(await screen.findByRole('button', { name: /Манифест PDF/ })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Добавить грузы/ })).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Отправить рейс' })).not.toBeInTheDocument()
})
