import { Card } from '@/components/ui/Card'
import { ErrorState } from '@/components/ui/ErrorState'
import { Spinner } from '@/components/ui/Spinner'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { useHealth } from '@/hooks/useHealth'

const dependencyNames: Record<string, string> = { database: 'PostgreSQL', redis: 'Redis', storage: 'Файловое хранилище' }

export function SystemStatusPage() {
  const { data, isPending, isError, error, refetch } = useHealth()

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Статус системы</h1>
        <p className="mt-1 text-sm text-muted">Проверка доступности API и зависимостей.</p>
      </header>

      {isPending && <Spinner />}
      {isError && <ErrorState message={error.message} onRetry={() => void refetch()} />}

      {data && (
        <Card title="API">
          <div className="mb-4 flex items-center gap-3">
            <span className="text-sm">Общий статус:</span>
            <StatusBadge
              tone={data.status === 'ok' ? 'ok' : 'warning'}
              label={data.status === 'ok' ? 'Работает' : 'Частично недоступно'}
            />
          </div>
          <ul className="divide-y divide-border">
            {Object.entries(data.checks).map(([name, check]) => (
              <li key={name} className="flex items-center justify-between py-2 text-sm">
                <span>{dependencyNames[name] ?? name}</span>
                <span className="flex items-center gap-3">
                  {check.status === 'ok' && check.latency_ms !== undefined && (
                    <span className="text-muted">{check.latency_ms} мс</span>
                  )}
                  <StatusBadge
                    tone={check.status === 'ok' ? 'ok' : 'error'}
                    label={check.status === 'ok' ? 'OK' : 'Ошибка'}
                  />
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  )
}
