import { screen, waitFor, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { api } from '@/services/api'
import { customer, page, shipment } from '@/test/fixtures'
import { makeUser, renderRoute } from '@/test/renderWithProviders'

afterEach(() => vi.restoreAllMocks())

function mockGet(overrides: Record<string, unknown> = {}) {
  return vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url in overrides) return { data: overrides[url] }
    if (url === '/shipments/') return page([shipment])
    if (url === '/shipments/42/') return { data: shipment }
    if (url === '/shipments/42/history/')
      return {
        data: [
          { id: 1, from_status: '', from_status_label: '', to_status: 'CREATED', to_status_label: 'Создан', comment: 'Груз создан', user_name: 'Айбек', created_at: shipment.created_at },
        ],
      }
    if (url === '/shipments/42/packages/') return { data: [] }
    if (url === '/warehouse/shipments/42/events/' || url === '/warehouse/shipments/42/photos/') return { data: [] }
    if (url === '/warehouse/locations/') return page([])
    if (url === '/documents/') return page([])
    if (url === '/shipments/42/tracking-link/') return { data: { enabled: true, url: null, created_at: null } }
    if (url === '/customers/') return page([customer])
    if (url === '/customers/7/') return { data: customer }
    throw new Error(`unexpected GET ${url}`)
  })
}

test('status filter chips are sent to the API as repeated params', async () => {
  const get = mockGet()
  renderRoute('/shipments', makeUser('MANAGER'))
  expect(await screen.findByText('CF7K2M9QX4TB')).toBeInTheDocument()

  const filters = screen.getByRole('group', { name: 'Фильтр по статусу' })
  await userEvent.click(within(filters).getByRole('button', { name: 'На складе' }))
  await userEvent.click(within(filters).getByRole('button', { name: 'Проблема' }))

  await waitFor(() => {
    const params = get.mock.calls.at(-1)?.[1]?.params as Record<string, unknown>
    expect(params.status).toEqual(['IN_WAREHOUSE', 'EXCEPTION'])
    expect(params.page).toBe(1)
  })
})

test('new shipment form validates, previews volume and sends a clean payload', async () => {
  mockGet()
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { ...shipment, id: 99 } })
  const { router } = renderRoute('/shipments/new?customer=7', makeUser('MANAGER'))

  await userEvent.click(await screen.findByRole('button', { name: 'Создать груз' }))
  expect(await screen.findByText('Опишите груз')).toBeInTheDocument()
  expect(screen.getByText('Укажите вес')).toBeInTheDocument()
  expect(post).not.toHaveBeenCalled()

  await userEvent.type(screen.getByLabelText('Описание груза'), 'Обувь')
  await userEvent.type(screen.getByLabelText('Отправитель'), 'Yiwu Shoes')
  await userEvent.type(screen.getByLabelText('Получатель'), 'Эрлан')
  await userEvent.type(screen.getByLabelText('Телефон получателя'), '+996 555 123 456')
  await userEvent.type(screen.getByLabelText('Город отправления'), 'Yiwu')
  await userEvent.type(screen.getByLabelText('Город назначения'), 'Бишкек')
  await userEvent.type(screen.getByLabelText('Вес, кг'), '12,5')
  await userEvent.type(screen.getByLabelText('Длина, см'), '100')
  await userEvent.type(screen.getByLabelText('Ширина, см'), '50')
  await userEvent.type(screen.getByLabelText('Высота, см'), '40')
  expect(screen.getByText('Объём: 0.200 м³')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Создать груз' }))
  await waitFor(() => expect(post).toHaveBeenCalled())
  const [url, body] = post.mock.calls[0] as [string, Record<string, unknown>]
  expect(url).toBe('/shipments/')
  expect(body).toMatchObject({ customer: 7, weight_kg: '12.5', length_cm: '100', pieces: 1, price: null, planned_delivery_date: null })
  await waitFor(() => expect(router.state.location.pathname).toBe('/shipments/99'))
})

test('detail page changes status and requires a reason for cancellation', async () => {
  mockGet()
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { ...shipment, status: 'RECEIVED' } })
  renderRoute('/shipments/42', makeUser('MANAGER'))

  const panel = (await screen.findByText('Сменить статус')).closest('section')!
  await userEvent.click(within(panel).getByRole('button', { name: 'Отменён' }))
  expect(within(panel).getByRole('button', { name: 'Перевести в «Отменён»' })).toBeDisabled()

  await userEvent.click(within(panel).getByRole('button', { name: 'Принят' }))
  await userEvent.type(within(panel).getByLabelText('Комментарий'), 'Принят на Дордое')
  await userEvent.click(within(panel).getByRole('button', { name: 'Перевести в «Принят»' }))

  expect(post).toHaveBeenCalledWith('/shipments/42/status/', { status: 'RECEIVED', comment: 'Принят на Дордое' })
  expect(await within(panel).findByText('Статус изменён: Принят.')).toBeInTheDocument()
  expect(screen.getByText('Груз создан', { exact: false })).toBeInTheDocument()
})

test('warehouse worker sees no price, no edit button, but can add packages', async () => {
  const { price: _price, currency: _currency, ...withoutFinance } = shipment
  mockGet({ '/shipments/42/': { ...withoutFinance, allowed_transitions: ['RECEIVED'] } })
  renderRoute('/shipments/42', makeUser('WAREHOUSE'))

  expect(await screen.findByText('CF7K2M9QX4TB')).toBeInTheDocument()
  expect(screen.queryByText('Стоимость перевозки')).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /Изменить/ })).not.toBeInTheDocument()
  expect(await screen.findByRole('button', { name: 'Добавить место' })).toBeInTheDocument()
})

test('closed shipment explains why the status cannot change', async () => {
  mockGet({ '/shipments/42/': { ...shipment, status: 'DELIVERED', allowed_transitions: [] } })
  renderRoute('/shipments/42', makeUser('OWNER'))
  expect(await screen.findByText('Груз закрыт — статус больше не меняется.')).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /Изменить/ })).not.toBeInTheDocument()
})
