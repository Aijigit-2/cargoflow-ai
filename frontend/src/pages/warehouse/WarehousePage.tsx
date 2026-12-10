import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Settings2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { Card } from '@/components/ui/Card'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { FormAlert } from '@/components/ui/FormAlert'
import { Pagination } from '@/components/ui/Pagination'
import { SearchInput } from '@/components/ui/SearchInput'
import { Spinner } from '@/components/ui/Spinner'
import { useAuth } from '@/features/auth/AuthContext'
import { useShipment } from '@/features/shipments/api'
import { ShipmentStatusBadge } from '@/features/shipments/ShipmentStatusBadge'
import { lookupShipment, useLocations, useWarehouseRegister } from '@/features/warehouse/api'
import { ScanInput } from '@/features/warehouse/ScanInput'
import { WarehousePanel } from '@/features/warehouse/WarehousePanel'
import { useListParams } from '@/hooks/useListParams'
import { formatDateTime, formatNumber } from '@/utils/format'

export function WarehousePage() {
  const { membership } = useAuth()
  const isManagement = membership?.role === 'OWNER' || membership?.role === 'MANAGER'
  const queryClient = useQueryClient()
  const [foundId, setFoundId] = useState(0)
  const lookup = useMutation({
    mutationFn: lookupShipment,
    onMutate: () => setFoundId(0),
    onSuccess: (shipment) => {
      queryClient.setQueryData(['shipments', shipment.id], shipment)
      setFoundId(shipment.id)
    },
  })
  // Read through the shipment query so warehouse operations below refresh what is shown.
  const found = useShipment(foundId).data

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Склад</h1>
          <p className="mt-1 text-sm text-muted">Приём, размещение и замер грузов. Сканер этикеток работает как клавиатура.</p>
        </div>
        {isManagement && (
          <Link to="/warehouse/locations" className="inline-flex items-center gap-2 rounded-md border border-border bg-surface px-4 py-2 text-sm font-medium hover:bg-background">
            <Settings2 className="size-4" aria-hidden /> Ячейки
          </Link>
        )}
      </header>

      <Card title="Найти груз">
        <ScanInput onCode={(code) => lookup.mutate(code)} loading={lookup.isPending} />
        {lookup.isError && (
          <div className="mt-3">
            <FormAlert message={lookup.error.message} />
          </div>
        )}
        {found && (
          <div className="mt-4 grid gap-4 border-t border-border pt-4 lg:grid-cols-2">
            <div className="space-y-1 text-sm">
              <div className="flex flex-wrap items-center gap-3">
                <Link to={`/shipments/${found.id}`} className="font-mono text-lg font-semibold text-primary hover:text-primary-hover">
                  {found.tracking_number}
                </Link>
                <ShipmentStatusBadge status={found.status} />
              </div>
              <p>
                {found.internal_number} · {found.description}
              </p>
              <p className="text-muted">
                {found.customer_name} · {found.origin_city} → {found.destination_city}
              </p>
              <p className="text-muted">
                {formatNumber(found.weight_kg)} кг · {found.pieces} мест
                {found.volume_m3 && ` · ${formatNumber(found.volume_m3)} м³`}
              </p>
              {found.current_trip && <p>Рейс: {found.current_trip.number}</p>}
            </div>
            <WarehousePanel key={found.id} shipment={found} />
          </div>
        )}
      </Card>

      <Card title="Грузы на складе">
        <Register />
      </Card>
    </div>
  )
}

function Register() {
  const list = useListParams()
  const location = list.get('location') ?? ''
  const locations = useLocations()
  const register = useWarehouseRegister({ search: list.search, location, page: list.page })

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-3">
        <SearchInput value={list.search} onChange={(search) => list.update({ search })} placeholder="Трек-номер, получатель, клиент" />
        <select
          aria-label="Ячейка"
          value={location}
          onChange={(e) => list.update({ location: e.target.value })}
          className="rounded-md border border-border bg-surface px-3 py-2 text-sm"
        >
          <option value="">Все ячейки</option>
          {locations.data?.results.map((l) => (
            <option key={l.id} value={l.id}>
              {l.code}
            </option>
          ))}
        </select>
      </div>
      {register.isPending ? (
        <Spinner />
      ) : register.isError ? (
        <ErrorState message={register.error.message} onRetry={() => void register.refetch()} />
      ) : register.data.count === 0 ? (
        <EmptyState title="На складе нет грузов" description="Найдите груз по коду и примите его на склад." />
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border text-muted">
                <tr>
                  <th className="py-2 pr-4 font-medium">Груз</th>
                  <th className="py-2 pr-4 font-medium">Ячейка</th>
                  <th className="py-2 pr-4 font-medium">Куда</th>
                  <th className="py-2 pr-4 text-right font-medium">Вес, кг</th>
                  <th className="py-2 pr-4 text-right font-medium">Мест</th>
                  <th className="py-2 pr-4 font-medium">Статус</th>
                  <th className="py-2 font-medium">Принят</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {register.data.results.map((s) => (
                  <tr key={s.id}>
                    <td className="py-2 pr-4">
                      <Link to={`/shipments/${s.id}`} className="font-mono text-primary hover:text-primary-hover">
                        {s.tracking_number}
                      </Link>
                      <span className="block text-xs text-muted">{s.customer_name}</span>
                    </td>
                    <td className="py-2 pr-4 font-mono">{s.location_code ?? '—'}</td>
                    <td className="py-2 pr-4">{s.destination_city}</td>
                    <td className="py-2 pr-4 text-right">{formatNumber(s.weight_kg)}</td>
                    <td className="py-2 pr-4 text-right">{s.pieces}</td>
                    <td className="py-2 pr-4">
                      <ShipmentStatusBadge status={s.status} />
                      {s.damage_reported && <span className="ml-2 text-xs text-danger">повреждение</span>}
                    </td>
                    <td className="py-2 whitespace-nowrap text-muted">{formatDateTime(s.received_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={list.page} pageSize={25} count={register.data.count} onPageChange={(page) => list.update({ page: String(page) }, false)} />
        </>
      )}
    </div>
  )
}
