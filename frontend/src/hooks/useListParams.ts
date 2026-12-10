import { useCallback } from 'react'
import { useSearchParams } from 'react-router'

/** List state (search, page, filters) kept in the URL so it survives reloads and can be shared. */
export function useListParams() {
  const [params, setParams] = useSearchParams()

  const update = useCallback(
    (changes: Record<string, string | string[] | null>, resetPage = true) => {
      setParams(
        (prev) => {
          const next = new URLSearchParams(prev)
          for (const [key, value] of Object.entries(changes)) {
            next.delete(key)
            if (Array.isArray(value)) value.forEach((v) => next.append(key, v))
            else if (value) next.set(key, value)
          }
          if (resetPage) next.delete('page')
          return next
        },
        { replace: true },
      )
    },
    [setParams],
  )

  return {
    search: params.get('search') ?? '',
    page: Number(params.get('page') ?? '1') || 1,
    getAll: (key: string) => params.getAll(key),
    get: (key: string) => params.get(key),
    update,
  }
}
