import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { ApiError } from '@/services/api'
import * as healthService from '@/services/health'
import { renderRoute } from '@/test/renderWithProviders'

afterEach(() => vi.restoreAllMocks())

test('shows dependency statuses from the API', async () => {
  vi.spyOn(healthService, 'fetchHealth').mockResolvedValue({
    status: 'degraded',
    checks: { database: { status: 'ok', latency_ms: 1.2 }, redis: { status: 'error', error: 'ConnectionError' } },
  })
  renderRoute('/')

  expect(await screen.findByText('Частично недоступно')).toBeInTheDocument()
  expect(screen.getByText('PostgreSQL')).toBeInTheDocument()
  expect(screen.getByText('1.2 мс')).toBeInTheDocument()
  expect(screen.getByText('Ошибка')).toBeInTheDocument()
})

test('shows an error state with retry when the API is unreachable', async () => {
  const spy = vi
    .spyOn(healthService, 'fetchHealth')
    .mockRejectedValue(new ApiError('Сервер недоступен. Проверьте подключение.', null, 'network_error'))
  renderRoute('/')

  expect(await screen.findByRole('alert')).toHaveTextContent('Сервер недоступен')
  await userEvent.click(screen.getByRole('button', { name: 'Повторить' }))
  expect(spy).toHaveBeenCalledTimes(2)
})

test('unknown route renders the not-found page', () => {
  vi.spyOn(healthService, 'fetchHealth').mockResolvedValue({ status: 'ok', checks: {} })
  renderRoute('/no-such-page')
  expect(screen.getByText('Страница не найдена')).toBeInTheDocument()
})
