import { screen, waitFor, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { api } from '@/services/api'
import { customer, page } from '@/test/fixtures'
import { makeUser, renderRoute } from '@/test/renderWithProviders'

afterEach(() => vi.restoreAllMocks())

test('manager creates a customer from the list page', async () => {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/customers/') return page([])
    if (url === '/customers/8/') return { data: { ...customer, id: 8, shipments_count: 0 } }
    if (url === '/shipments/') return page([])
    if (url === '/customers/8/portal-access/') return { data: { members: [], invitations: [] } }
    throw new Error(url)
  })
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { ...customer, id: 8 } })
  const { router } = renderRoute('/customers', makeUser('MANAGER'))

  expect(await screen.findByText('Клиентов пока нет')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /Новый клиент/ }))
  const dialog = screen.getByRole('dialog', { name: 'Новый клиент' })
  await userEvent.type(within(dialog).getByLabelText('Имя / контактное лицо'), 'Нурлан')
  await userEvent.type(within(dialog).getByLabelText('Телефон'), 'abc')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Добавить клиента' }))
  expect(await within(dialog).findByText('Введите телефон, например +996 555 123 456')).toBeInTheDocument()

  await userEvent.clear(within(dialog).getByLabelText('Телефон'))
  await userEvent.type(within(dialog).getByLabelText('Телефон'), '+996 555 123 456')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Добавить клиента' }))

  await waitFor(() => expect(router.state.location.pathname).toBe('/customers/8'))
  expect(post).toHaveBeenCalledWith('/customers/', expect.objectContaining({ name: 'Нурлан', phone: '+996 555 123 456' }))
})

test('dispatcher sees customers read-only', async () => {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/billing/subscription/') throw new Error('not needed here')
    return page([customer])
  })
  renderRoute('/customers', makeUser('DISPATCHER'))
  expect(await screen.findByText('Айгерим')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Новый клиент/ })).not.toBeInTheDocument()
})
