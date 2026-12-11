import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/services/api'
import { call, cleanParams } from '@/services/http'
import type { Paginated } from '@/types/api'
import type { Shipment } from '@/types/shipments'
import type { Measurement, ShipmentPhoto, WarehouseEvent, WarehouseLocation, WarehouseShipment } from '@/types/warehouse'

const base = '/warehouse/shipments'

export function useLocations(params: { is_active?: boolean; search?: string } = {}) {
  return useQuery({
    queryKey: ['warehouse', 'locations', params],
    queryFn: () =>
      call(api.get<Paginated<WarehouseLocation>>('/warehouse/locations/', { params: cleanParams({ ...params, page_size: 200 }) })),
  })
}

export function useSaveLocation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: Partial<WarehouseLocation>) =>
      call(
        id
          ? api.patch<WarehouseLocation>(`/warehouse/locations/${id}/`, body)
          : api.post<WarehouseLocation>('/warehouse/locations/', body),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['warehouse', 'locations'] }),
  })
}

export interface RegisterQuery {
  search?: string
  location?: string
  status?: string
  page?: number
}

export function useWarehouseRegister(query: RegisterQuery) {
  return useQuery({
    queryKey: ['warehouse', 'register', query],
    queryFn: () => call(api.get<Paginated<WarehouseShipment>>(`${base}/`, { params: cleanParams({ ...query, page_size: 25 }) })),
    placeholderData: keepPreviousData,
  })
}

export function lookupShipment(code: string) {
  return call(api.get<Shipment>(`${base}/lookup/`, { params: { code } }))
}

export function useWarehouseEvents(id: number) {
  return useQuery({
    queryKey: ['shipments', id, 'warehouse-events'],
    queryFn: () => call(api.get<WarehouseEvent[]>(`${base}/${id}/events/`)),
  })
}

export function usePhotos(id: number) {
  return useQuery({
    queryKey: ['shipments', id, 'photos'],
    queryFn: () => call(api.get<ShipmentPhoto[]>(`${base}/${id}/photos/`)),
    staleTime: 60_000, // signed URLs live for a few minutes
  })
}

/** Every warehouse operation changes the shipment, its history and the register. */
function useOperation<TBody>(id: number, path: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (body: TBody) => call(api.post<Shipment>(`${base}/${id}/${path}/`, body)),
    onSuccess: (shipment) => {
      queryClient.setQueryData(['shipments', id], shipment)
      void queryClient.invalidateQueries({ queryKey: ['shipments'] })
      void queryClient.invalidateQueries({ queryKey: ['warehouse'] })
    },
  })
}

export const useReceive = (id: number) =>
  useOperation<Measurement & { location: number | null; is_damaged: boolean }>(id, 'receive')
export const useMove = (id: number) => useOperation<{ location: number; comment?: string }>(id, 'move')
export const useMeasure = (id: number) => useOperation<Measurement>(id, 'measure')
export const useReportDamage = (id: number) => useOperation<{ comment: string }>(id, 'damage')

export function useUploadPhoto(id: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ file, caption }: { file: File; caption: string }) => {
      const form = new FormData()
      form.append('file', file)
      form.append('caption', caption)
      return call(api.post<ShipmentPhoto>(`${base}/${id}/photos/`, form))
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['shipments', id] }),
  })
}
