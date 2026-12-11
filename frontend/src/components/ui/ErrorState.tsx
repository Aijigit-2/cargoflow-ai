import { TriangleAlert } from 'lucide-react'

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-card border border-danger/30 bg-danger/5 p-4">
      <TriangleAlert className="mt-0.5 size-5 text-danger" aria-hidden />
      <div className="flex-1">
        <p className="text-sm text-text">{message}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-2 text-sm font-medium text-primary hover:text-primary-hover"
          >
            Повторить
          </button>
        )}
      </div>
    </div>
  )
}
