import { AxiosError } from 'axios'

import type { HealthResponse } from '@/types/api'

import { api, toApiError } from './api'

/** Health returns 503 with a valid body when a dependency is down — that is data, not a failure. */
export async function fetchHealth(): Promise<HealthResponse> {
  try {
    const { data } = await api.get<HealthResponse>('/health/')
    return data
  } catch (error) {
    if (error instanceof AxiosError && error.response?.status === 503 && error.response.data?.checks) {
      return error.response.data as HealthResponse
    }
    throw toApiError(error)
  }
}
