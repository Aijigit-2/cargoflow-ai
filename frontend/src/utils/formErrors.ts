import type { FieldValues, Path, UseFormSetError } from 'react-hook-form'

import { ApiError, toApiError } from '@/services/api'

/** Put backend field errors onto the form; return a general message for everything else. */
export function applyApiErrors<T extends FieldValues>(error: unknown, fields: Path<T>[], setError: UseFormSetError<T>) {
  const apiError = error instanceof ApiError ? error : toApiError(error)
  let assigned = false
  for (const field of fields) {
    const message = apiError.fieldError(field)
    if (message) {
      setError(field, { type: 'server', message })
      assigned = true
    }
  }
  return assigned ? null : apiError.message
}
