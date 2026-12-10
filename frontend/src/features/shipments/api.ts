import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/services/api'
import { call, cleanParams } from '@/services/http'
import type { Paginated } from '@/types/api'
import type { Package, Shipment, ShipmentListItem, ShipmentStatus, StatusEvent } from '@/types/shipments'

export interface ShipmentQuery {
  search?: string
  status?: ShipmentStatus[]
  customer?: number
  ordering?: string
  page?: number
  page_size?: number
}

export type ShipmentInput = Partial<Omit<Shipment, 'id' | 'tracking_number' | 'internal_number' | 'status'>>

export function useShipments(query: ShipmentQuery) {
  return useQuery({
    queryKey: ['shipments', 'list', query],
    queryFn: () =>
      call(
        api.get<Paginated<ShipmentListItem>>('/shipments/', {
          params: cleanParams({ ...query }),
          paramsSerializer: { indexes: null }, // status=A&status=B
        }),
      ),
    placeholderData: keepPreviousData,
  })
}

export function useShipment(id: number) {
  return useQuery({
    queryKey: ['shipments', id],
    queryFn: () => call(api.get<Shipment>(`/shipments/${id}/`)),
    enabled: Number.isInteger(id) && id > 0,
  })
}

export function useShipmentHistory(id: number) {
  return useQuery({
    queryKey: ['shipments', id, 'history'],
    queryFn: () => call(api.get<StatusEvent[]>(`/shipments/${id}/history/`)),
  })
}

export function usePackages(id: number) {
  return useQuery({
    queryKey: ['shipments', id, 'packages'],
    queryFn: () => call(api.get<Package[]>(`/shipments/${id}/packages/`)),
  })
}

function useInvalidateShipments() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: ['shipments'] })
}

export function useSaveShipment() {
  const invalidate = useInvalidateShipments()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: ShipmentInput & { id?: number }) =>
      call(id ? api.patch<Shipment>(`/shipments/${id}/`, body) : api.post<Shipment>('/shipments/', body)),
    onSuccess: () => {
      void invalidate()
      void queryClient.invalidateQueries({ queryKey: ['customers'] })
    },
  })
}

export function useDeleteShipment() {
  const invalidate = useInvalidateShipments()
  return useMutation({
    mutationFn: (id: number) => call(api.delete<void>(`/shipments/${id}/`)),
    onSuccess: invalidate,
  })
}

export function useChangeStatus(id: number) {
  const invalidate = useInvalidateShipments()
  return useMutation({
    mutationFn: (body: { status: ShipmentStatus; comment: string }) =>
      call(api.post<Shipment>(`/shipments/${id}/status/`, body)),
    onSuccess: invalidate,
  })
}

export function useAddPackage(id: number) {
  const invalidate = useInvalidateShipments()
  return useMutation({
    mutationFn: (body: Partial<Package>) => call(api.post<Package>(`/shipments/${id}/packages/`, body)),
    onSuccess: invalidate,
  })
}

export function useDeletePackage(id: number) {
  const invalidate = useInvalidateShipments()
  return useMutation({
    mutationFn: (packageId: number) => call(api.delete<void>(`/shipments/${id}/packages/${packageId}/`)),
    onSuccess: invalidate,
  })
}
