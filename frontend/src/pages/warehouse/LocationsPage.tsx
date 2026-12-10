import { type FormEvent, useState } from 'react'
import { Link } from 'react-router'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { useLocations, useSaveLocation } from '@/features/warehouse/api'
import { ApiError } from '@/services/api'

export function LocationsPage() {
  const locations = useLocations()
  const save = useSaveLocation()
  const [code, setCode] = useState('')
  const [name, setName] = useState('')
  const [error, setError] = useState<string | null>(null)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    try {
      await save.mutateAsync({ code, name })
      setCode('')
      setName('')
    } catch (e) {
      setError(e instanceof ApiError ? (e.fieldError('code') ?? e.message) : 'Ошибка')
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <header>
        <Link to="/warehouse" className="text-sm text-muted hover:text-text">
          ← Склад
        </Link>
        <h1 className="mt-1 text-2xl font-semibold">Ячейки склада</h1>
        <p className="mt-1 text-sm text-muted">Зоны, стеллажи или ячейки, например «A-01». Код печатается на ярлыке ячейки.</p>
      </header>
      <Card title="Новая ячейка">
        <form onSubmit={(e) => void submit(e)} className="grid gap-3 sm:grid-cols-[1fr_2fr_auto] sm:items-end">
          <TextField label="Код" required value={code} onChange={(e) => setCode(e.target.value)} maxLength={32} />
          <TextField label="Описание" value={name} onChange={(e) => setName(e.target.value)} maxLength={100} />
          <Button type="submit" loading={save.isPending} disabled={!code.trim()}>
            Добавить
          </Button>
        </form>
        <div className="mt-3">
          <FormAlert message={error} />
        </div>
      </Card>
      <Card>
        {locations.isPending ? (
          <Spinner />
        ) : locations.isError ? (
          <ErrorState message={locations.error.message} onRetry={() => void locations.refetch()} />
        ) : locations.data.count === 0 ? (
          <EmptyState title="Ячеек пока нет" />
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border text-muted">
              <tr>
                <th className="py-2 pr-4 font-medium">Код</th>
                <th className="py-2 pr-4 font-medium">Описание</th>
                <th className="py-2 pr-4 text-right font-medium">Грузов сейчас</th>
                <th className="py-2 text-right font-medium">Статус</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {locations.data.results.map((l) => (
                <tr key={l.id} className={l.is_active ? '' : 'text-muted'}>
                  <td className="py-2 pr-4 font-mono font-medium">{l.code}</td>
                  <td className="py-2 pr-4">{l.name || '—'}</td>
                  <td className="py-2 pr-4 text-right">{l.shipments_count}</td>
                  <td className="py-2 text-right">
                    <Button variant="ghost" onClick={() => save.mutate({ id: l.id, is_active: !l.is_active })}>
                      {l.is_active ? 'Отключить' : 'Включить'}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  )
}
