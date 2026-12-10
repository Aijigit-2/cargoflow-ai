import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { EmptyState } from '@/components/ui/EmptyState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Modal } from '@/components/ui/Modal'
import { SearchInput } from '@/components/ui/SearchInput'
import { Spinner } from '@/components/ui/Spinner'
import { useShipments } from '@/features/shipments/api'
import type { Trip } from '@/types/trips'
import { formatNumber } from '@/utils/format'

import { useAddToTrip } from './api'

/** Pick shipments that are ready for dispatch and put them into the trip. */
export function AddShipmentsModal({ trip, open, onClose }: { trip: Trip; open: boolean; onClose: () => void }) {
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const candidates = useShipments({ status: ['READY_FOR_DISPATCH'], search, page_size: 100, ordering: 'destination_city' })
  const add = useAddToTrip(trip.id)

  const rows = candidates.data?.results ?? []
  const chosen = rows.filter((s) => selected.has(s.id))
  const weight = chosen.reduce((sum, s) => sum + Number(s.weight_kg), Number(trip.total_weight_kg ?? 0))
  const volume = chosen.reduce((sum, s) => sum + Number(s.volume_m3 ?? 0), Number(trip.total_volume_m3 ?? 0))
  const overWeight = trip.max_weight_kg !== null && weight > Number(trip.max_weight_kg)
  const overVolume = trip.max_volume_m3 !== null && volume > Number(trip.max_volume_m3)

  const toggle = (id: number) =>
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })

  const close = () => {
    setSelected(new Set())
    add.reset()
    onClose()
  }

  return (
    <Modal open={open} title={`Добавить грузы в рейс ${trip.number}`} onClose={close}>
      <div className="space-y-3">
        <SearchInput value={search} onChange={setSearch} placeholder="Трек-номер, получатель, клиент" />
        {add.isError && <FormAlert message={add.error.message} />}
        <div className="max-h-80 overflow-y-auto rounded-md border border-border">
          {candidates.isPending ? (
            <Spinner />
          ) : rows.length === 0 ? (
            <EmptyState title="Нет грузов, готовых к отправке" description="Переведите грузы на складе в статус «Готов к отправке»." />
          ) : (
            <ul className="divide-y divide-border text-sm">
              {rows.map((s) => (
                <li key={s.id}>
                  <label className="flex cursor-pointer items-start gap-3 px-3 py-2 hover:bg-background">
                    <input type="checkbox" className="mt-1" checked={selected.has(s.id)} onChange={() => toggle(s.id)} />
                    <span className="flex-1">
                      <span className="font-mono">{s.tracking_number}</span> · {s.destination_city}
                      <span className="block text-xs text-muted">
                        {s.customer_name} · {formatNumber(s.weight_kg)} кг · {s.pieces} мест
                        {s.volume_m3 && ` · ${formatNumber(s.volume_m3)} м³`}
                      </span>
                    </span>
                  </label>
                </li>
              ))}
            </ul>
          )}
        </div>
        <p className={`text-sm ${overWeight || overVolume ? 'text-danger' : 'text-muted'}`}>
          С выбранными: {formatNumber(weight)} кг
          {trip.max_weight_kg && ` из ${formatNumber(trip.max_weight_kg)}`} · {formatNumber(volume)} м³
          {trip.max_volume_m3 && ` из ${formatNumber(trip.max_volume_m3)}`}
        </p>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={close}>
            Отмена
          </Button>
          <Button
            loading={add.isPending}
            disabled={chosen.length === 0}
            onClick={() => add.mutate(chosen.map((s) => s.id), { onSuccess: close })}
          >
            Добавить ({chosen.length})
          </Button>
        </div>
      </div>
    </Modal>
  )
}
