import axios, { AxiosError } from 'axios'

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

  constructor(message: string, status: number | null, code: string, details: Record<string, unknown> = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

/** Convert any axios failure into a predictable ApiError for the UI. */
export function toApiError(error: unknown): ApiError {
  if (error instanceof AxiosError) {
    const body = error.response?.data as Partial<ApiErrorBody> | undefined
    if (body?.error) {
      return new ApiError(body.error.message, error.response?.status ?? null, body.error.code, body.error.details)
    }
    if (!error.response) {
      return new ApiError('Сервер недоступен. Проверьте подключение.', null, 'network_error')
    }
    return new ApiError(`Ошибка сервера (${error.response.status}).`, error.response.status, 'http_error')
  }
  return new ApiError('Неизвестная ошибка.', null, 'unknown')
}
