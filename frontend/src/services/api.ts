import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'

import { session } from '@/features/auth/session'
import type { ApiErrorBody } from '@/types/api'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? '/api/v1',
  timeout: 15_000,
  withCredentials: true,
})

export class ApiError extends Error {
  readonly status: number | null
  readonly code: string
  readonly details: Record<string, unknown>
  readonly reason: string | undefined

  constructor(
    message: string,
    status: number | null,
    code: string,
    details: Record<string, unknown> = {},
    reason?: string,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
    this.reason = reason
  }

  /** First message for a form field from a DRF validation error, if any. */
  fieldError(field: string): string | undefined {
    const value = this.details[field]
    if (Array.isArray(value)) return String(value[0])
    if (typeof value === 'string') return value
    return undefined
  }
}

function firstMessage(details: Record<string, unknown>): string | undefined {
  for (const value of Object.values(details)) {
    if (typeof value === 'string') return value
    if (Array.isArray(value) && typeof value[0] === 'string') return value[0]
  }
  return undefined
}

/** Convert any axios failure into a predictable ApiError for the UI. */
export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error
  if (error instanceof AxiosError) {
    const body = error.response?.data as Partial<ApiErrorBody> | undefined
    if (body?.error) {
      const { message, code, details, reason } = body.error
      const detailText = typeof details?.detail === 'string' ? details.detail : undefined
      // A business-rule error carries one meaningful message; show it instead of the generic one.
      const text = detailText ?? (reason ? firstMessage(details) : undefined) ?? message
      return new ApiError(text, error.response?.status ?? null, code, details, reason)
    }
    if (!error.response) {
      return new ApiError('Сервер недоступен. Проверьте подключение.', null, 'network_error')
    }
    return new ApiError(`Ошибка сервера (${error.response.status}).`, error.response.status, 'http_error')
  }
  return new ApiError('Неизвестная ошибка.', null, 'unknown')
}

api.interceptors.request.use((config) => {
  const token = session.getAccessToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  const organization = session.getOrganization()
  // Portal requests name their (client) company explicitly; keep that.
  if (organization && !config.headers['X-Organization']) config.headers['X-Organization'] = organization
  return config
})

// --- Transparent access-token refresh (one refresh at a time) ---
let refreshing: Promise<string | null> | null = null
let onSessionExpired: () => void = () => {}

export function setSessionExpiredHandler(handler: () => void) {
  onSessionExpired = handler
}

export function refreshAccessToken(): Promise<string | null> {
  refreshing ??= api
    .post<{ access: string }>('/auth/refresh/')
    .then(({ data }) => {
      session.setAccessToken(data.access)
      return data.access
    })
    .catch(() => {
      session.setAccessToken(null)
      return null
    })
    .finally(() => {
      refreshing = null
    })
  return refreshing
}

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean }

api.interceptors.response.use(undefined, async (error: unknown) => {
  if (!(error instanceof AxiosError) || error.response?.status !== 401 || !error.config) throw error
  const config = error.config as RetriableConfig
  if (config._retried || config.url?.startsWith('/auth/')) throw error

  config._retried = true
  const token = await refreshAccessToken()
  if (!token) {
    onSessionExpired()
    throw error
  }
  return api(config)
})
