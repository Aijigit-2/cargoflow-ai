import { screen, waitFor, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { api } from '@/services/api'
import { page, shipment } from '@/test/fixtures'
import { makeUser, renderRoute } from '@/test/renderWithProviders'

afterEach(() => vi.restoreAllMocks())

const cell = { id: 5, code: 'A-01', name: 'Стеллаж A', is_active: true, shipments_count: 0, created_at: shipment.created_at }

function mockGet() {
  return vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/warehouse/shipments/') return page([])
    if (url === '/warehouse/locations/') return page([cell])
    if (url === '/warehouse/shipments/lookup/') return { data: shipment }
    if (url === '/shipments/42/') return { data: shipment }
    throw new Error(`unexpected GET ${url}`)
  })
}

test('scanned code finds the shipment and it can be received into a cell', async () => {
  const get = mockGet()
  const received = { ...shipment, status: 'IN_WAREHOUSE', status_label: 'На складе', location_code: 'A-01', received_at: shipment.created_at }
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: received })
  renderRoute('/warehouse', makeUser('WAREHOUSE'))

  // USB scanners type the code and press Enter.
  await userEvent.type(await screen.findByLabelText('Код груза'), 'cf7k2m9qx4tb-2{Enter}')
  expect(await screen.findByRole('link', { name: 'CF7K2M9QX4TB' })).toBeInTheDocument()
  expect(get).toHaveBeenCalledWith('/warehouse/shipments/lookup/', { params: { code: 'cf7k2m9qx4tb-2' } })

  await userEvent.click(screen.getByRole('button', { name: 'Принять на склад' }))
  const dialog = await screen.findByRole('dialog', { name: 'Приём на склад' })
  await userEvent.selectOptions(within(dialog).getByLabelText('Ячейка'), '5')
  await userEvent.type(within(dialog).getByLabelText('Длина, см'), '50')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Принять на склад' }))
  expect(await within(dialog).findByText('Укажите все три размера или ни одного')).toBeInTheDocument()
  expect(post).not.toHaveBeenCalled()

  await userEvent.type(within(dialog).getByLabelText('Ширина, см'), '40')
  await userEvent.type(within(dialog).getByLabelText('Высота, см'), '30')
  await userEvent.type(within(dialog).getByLabelText('Вес, кг'), '44,5')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Принять на склад' }))

  await waitFor(() =>
    expect(post).toHaveBeenCalledWith('/warehouse/shipments/42/receive/', {
      weight_kg: '44.5',
      length_cm: '50',
      width_cm: '40',
      height_cm: '30',
      location: 5,
      is_damaged: false,
    }),
  )
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
})

test('unknown code shows the server message', async () => {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/warehouse/shipments/lookup/') {
      const { AxiosError } = await import('axios')
      throw new AxiosError('404', '404', undefined, undefined, {
        status: 404,
        data: { error: { code: 'not_found', message: 'Груз с таким кодом не найден.', details: {}, request_id: 'r' } },
      } as never)
    }
    if (url === '/warehouse/shipments/') return page([])
    if (url === '/warehouse/locations/') return page([])
    throw new Error(`unexpected GET ${url}`)
  })
  renderRoute('/warehouse', makeUser('WAREHOUSE'))
  await userEvent.type(await screen.findByLabelText('Код груза'), 'NOPE{Enter}')
  expect(await screen.findByText('Груз с таким кодом не найден.')).toBeInTheDocument()
})

test('dispatcher sees the register but no warehouse operations; cells page is for management', async () => {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/warehouse/shipments/') return page([{ ...shipment, status: 'IN_WAREHOUSE', location_code: 'A-01' }])
    if (url === '/warehouse/locations/') return page([cell])
    if (url === '/warehouse/shipments/lookup/') return { data: shipment }
    if (url === '/shipments/42/') return { data: shipment }
    throw new Error(`unexpected GET ${url}`)
  })
  renderRoute('/warehouse', makeUser('DISPATCHER'))
  expect(await screen.findByRole('cell', { name: 'A-01' })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Ячейки' })).not.toBeInTheDocument()
  await userEvent.type(screen.getByLabelText('Код груза'), 'CF7K2M9QX4TB{Enter}')
  expect(await screen.findByText(/Ош Текстиль · Guangzhou/)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Принять на склад' })).not.toBeInTheDocument()
})
