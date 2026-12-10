import { screen, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { api } from '@/services/api'
import { makeUser, renderRoute } from '@/test/renderWithProviders'

afterEach(() => vi.restoreAllMocks())

const page = <T,>(results: T[]) => ({ data: { count: results.length, next: null, previous: null, results } })

function mockTeamApi() {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/organizations/members/') {
      return page([
        { id: 1, email: 'owner@example.com', full_name: 'Айбек', phone: '', role: 'OWNER', is_active: true, created_at: '' },
        { id: 2, email: 'store@example.com', full_name: 'Бакыт', phone: '', role: 'WAREHOUSE', is_active: true, created_at: '' },
      ])
    }
    if (url === '/organizations/invitations/') return page([])
    throw new Error(`unexpected GET ${url}`)
  })
  return vi.spyOn(api, 'post').mockResolvedValue({ data: { id: 10 } })
}

test('owner sees members and can invite an employee', async () => {
  const post = mockTeamApi()
  renderRoute('/team', makeUser('OWNER'))

  expect(await screen.findByText('store@example.com')).toBeInTheDocument()
  expect(screen.getByLabelText('Роль store@example.com')).toHaveValue('WAREHOUSE')
  expect(screen.queryByLabelText('Роль owner@example.com')).not.toBeInTheDocument() // cannot edit self

  const inviteCard = screen.getByText('Пригласить сотрудника').closest('section')!
  await userEvent.type(within(inviteCard).getByLabelText('Email сотрудника'), 'new@example.com')
  await userEvent.selectOptions(within(inviteCard).getByLabelText('Роль'), 'DISPATCHER')
  await userEvent.click(within(inviteCard).getByRole('button', { name: 'Пригласить' }))

  expect(post).toHaveBeenCalledWith('/organizations/invitations/', { email: 'new@example.com', role: 'DISPATCHER' })
  expect(await screen.findByText('Приглашение отправлено на new@example.com.')).toBeInTheDocument()
})

test('deactivating a member asks for confirmation first', async () => {
  mockTeamApi()
  const patch = vi.spyOn(api, 'patch').mockResolvedValue({ data: {} })
  renderRoute('/team', makeUser('OWNER'))

  await userEvent.click(await screen.findByRole('button', { name: 'Отключить' }))
  expect(patch).not.toHaveBeenCalled()
  const dialog = screen.getByRole('dialog')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Отключить' }))
  expect(patch).toHaveBeenCalledWith('/organizations/members/2/', { is_active: false })
})

test('manager sees the team read-only', async () => {
  mockTeamApi()
  renderRoute('/team', makeUser('MANAGER'))

  expect(await screen.findByText('store@example.com')).toBeInTheDocument()
  expect(screen.queryByText('Пригласить сотрудника')).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Отключить' })).not.toBeInTheDocument()
})

test('warehouse worker has no team access and no menu item', async () => {
  renderRoute('/team', makeUser('WAREHOUSE'))
  expect(await screen.findByText('Недостаточно прав')).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Команда' })).not.toBeInTheDocument()
})
