import { ChevronLeft, ChevronRight } from 'lucide-react'

import { Button } from './Button'

interface PaginationProps {
  page: number
  pageSize: number
  count: number
  onPageChange: (page: number) => void
}

export function Pagination({ page, pageSize, count, onPageChange }: PaginationProps) {
  const pages = Math.max(1, Math.ceil(count / pageSize))
  if (count === 0) return null
  const from = (page - 1) * pageSize + 1
  const to = Math.min(page * pageSize, count)
  return (
    <div className="flex items-center justify-between gap-3 pt-3 text-sm text-muted">
      <span>
        {from}–{to} из {count}
      </span>
      <div className="flex items-center gap-1">
        <Button variant="ghost" aria-label="Предыдущая страница" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
          <ChevronLeft className="size-4" aria-hidden />
        </Button>
        <span>
          {page} / {pages}
        </span>
        <Button variant="ghost" aria-label="Следующая страница" disabled={page >= pages} onClick={() => onPageChange(page + 1)}>
          <ChevronRight className="size-4" aria-hidden />
        </Button>
      </div>
    </div>
  )
}
