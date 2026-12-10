import { AxiosError, AxiosHeaders } from 'axios'

import { toApiError } from './api'

function axiosErrorWith(status: number, data: unknown) {
  const config = { headers: new AxiosHeaders() }
  return new AxiosError('fail', 'ERR', config, null, { status, data, statusText: '', headers: {}, config })
}

test('maps backend error envelope', () => {
  const err = toApiError(
    axiosErrorWith(400, {
      error: { code: 'validation_error', message: 'Проверьте данные', details: { weight_kg: ['bad'] }, request_id: 'x' },
    }),
  )
  expect(err.code).toBe('validation_error')
  expect(err.status).toBe(400)
  expect(err.details).toEqual({ weight_kg: ['bad'] })
})

test('maps network failure', () => {
  const err = toApiError(new AxiosError('Network Error', 'ERR_NETWORK'))
  expect(err.code).toBe('network_error')
  expect(err.status).toBeNull()
})
