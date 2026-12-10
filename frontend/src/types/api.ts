/** Error envelope returned by every backend endpoint (see backend apps/core/exceptions.py). */
export interface ApiErrorBody {
  error: {
    code: string
    message: string
    details: Record<string, unknown>
    request_id: string
    /** Business rule code set by the backend service (e.g. trip_locked). */
    reason?: string
  }
}

export type DependencyStatus = { status: 'ok'; latency_ms?: number } | { status: 'error'; error: string }

export interface HealthResponse {
  status: 'ok' | 'degraded'
  checks: Record<string, DependencyStatus>
}

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}
