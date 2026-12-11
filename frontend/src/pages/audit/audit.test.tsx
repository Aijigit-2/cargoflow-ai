import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { api } from '@/services/api'
import { page } from '@/test/fixtures'
import { makeUser, renderRoute } from '@/test/renderWithProviders'
import type { AuditEntry } from '@/types/audit'

afterEach(() => vi.restoreAllMocks())

const entry: AuditEntry = {
  id: 1,
  created_at: '2026-12-10T09:00:00Z',
  actor_email: 'owner@example.com',
  action: 'member.changed',
  action_label: 'Изменён сотрудник',
  target_type: 'membership',
  target_id: '5',
  target_label: 'worker@example.com',
  data: { role: 'DISPATCHER' },
}

test('owner reads the audit log and filters by action', async () => {
  const get = vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/audit/') return page([entry])
    if (url === '/notifications/unread-count/') return { data: { unread: 0 } }
    throw new Error(url)
  })
  renderRoute('/audit', makeUser('OWNER'))
  expect(await screen.findByText('worker@example.com')).toBeInTheDocument()
  expect(screen.getByText('role: DISPATCHER')).toBeInTheDocument()
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Действие' }), 'data.exported')
  expect(get).toHaveBeenLastCalledWith('/audit/', { params: { page: 1, page_size: 50, action: 'data.exported' } })
})

test('manager cannot open the audit log', async () => {
  vi.spyOn(api, 'get').mockRejectedValue(new Error('not needed'))
  renderRoute('/audit', makeUser('MANAGER'))
  expect(await screen.findByRole('navigation')).toBeInTheDocument()
  expect(screen.queryByRole('heading', { name: 'Журнал действий' })).not.toBeInTheDocument()
})
