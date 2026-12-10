import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'

import { session } from '@/features/auth/session'

import { api, setSessionExpiredHandler } from './api'

afterEach(() => {
  api.defaults.adapter = undefined
  session.setAccessToken(null)
  localStorage.clear()
})

function respond(config: InternalAxiosRequestConfig, status: number, data: unknown) {
  const response = { status, data, statusText: '', headers: {}, config }
  if (status >= 400) throw new AxiosError('fail', 'ERR', config, null, response)
  return Promise.resolve(response)
}

test('expired access token is refreshed once and the request retried', async () => {
  session.setAccessToken('expired')
  session.setOrganization('silk-road')
  const seen: { url?: string; auth?: string; org?: string }[] = []

  api.defaults.adapter = async (config) => {
    const headers = AxiosHeaders.from(config.headers)
    seen.push({ url: config.url, auth: String(headers.get('Authorization')), org: String(headers.get('X-Organization')) })
    if (config.url === '/auth/refresh/') return respond(config, 200, { access: 'fresh' })
    if (headers.get('Authorization') === 'Bearer expired') return respond(config, 401, {})
    return respond(config, 200, { ok: true })
  }

  const { data } = await api.get('/organizations/members/')
  expect(data).toEqual({ ok: true })
  expect(seen.map((s) => s.url)).toEqual(['/organizations/members/', '/auth/refresh/', '/organizations/members/'])
  expect(seen[2].auth).toBe('Bearer fresh')
  expect(seen[2].org).toBe('silk-road')
})

test('failed refresh ends the session', async () => {
  session.setAccessToken('expired')
  const expired = vi.fn()
  setSessionExpiredHandler(expired)
  api.defaults.adapter = async (config) => respond(config, 401, {})

  await expect(api.get('/organizations/members/')).rejects.toBeInstanceOf(AxiosError)
  expect(expired).toHaveBeenCalledTimes(1)
  expect(session.getAccessToken()).toBeNull()
})
