import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/services/api'
import { call, cleanParams } from '@/services/http'
import type { Paginated } from '@/types/api'
import type { Trip, TripAction, TripItem, TripListItem, TripStatus, TripStatusEvent } from '@/types/trips'

export interface TripQuery {
  search?: string
  status?: TripStatus[]
  ordering?: string
  page?: number
}

export type TripInput = Partial<
  Omit<Trip, 'id' | 'number' | 'status' | 'status_label' | 'allowed_actions' | 'departed_at' | 'arrived_at'>
>

export function useTrips(query: TripQuery) {
  return useQuery({
    queryKey: ['trips', 'list', query],
    queryFn: () =>
      call(
        api.get<Paginated<TripListItem>>('/trips/', {
          params: cleanParams({ ...query, page_size: 25 }),
          paramsSerializer: { indexes: null },
        }),
      ),
    placeholderData: keepPreviousData,
  })
}

export function useTrip(id: number) {
  return useQuery({
    queryKey: ['trips', id],
    queryFn: () => call(api.get<Trip>(`/trips/${id}/`)),
    enabled: Number.isInteger(id) && id > 0,
  })
}

export function useTripItems(id: number) {
  return useQuery({
    queryKey: ['trips', id, 'items'],
    queryFn: () => call(api.get<TripItem[]>(`/trips/${id}/shipments/`)),
  })
}

export function useTripHistory(id: number) {
  return useQuery({
    queryKey: ['trips', id, 'history'],
    queryFn: () => call(api.get<TripStatusEvent[]>(`/trips/${id}/history/`)),
  })
}

/** Trip changes also change shipment statuses, so both caches are refreshed. */
function useInvalidate() {
  const queryClient = useQueryClient()
  return () => {
    void queryClient.invalidateQueries({ queryKey: ['trips'] })
    void queryClient.invalidateQueries({ queryKey: ['shipments'] })
    void queryClient.invalidateQueries({ queryKey: ['warehouse'] })
  }
}

export function useSaveTrip() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: ({ id, ...body }: TripInput & { id?: number }) =>
      call(id ? api.patch<Trip>(`/trips/${id}/`, body) : api.post<Trip>('/trips/', body)),
    onSuccess: invalidate,
  })
}

export function useAddToTrip(id: number) {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (shipmentIds: number[]) => call(api.post<TripItem[]>(`/trips/${id}/shipments/`, { shipment_ids: shipmentIds })),
    onSuccess: invalidate,
  })
}

export function useRemoveFromTrip(id: number) {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (shipmentId: number) => call(api.delete<void>(`/trips/${id}/shipments/${shipmentId}/`)),
    onSuccess: invalidate,
  })
}

export function useTripAction(id: number) {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (body: { action: TripAction; comment: string }) => call(api.post<Trip>(`/trips/${id}/action/`, body)),
    onSuccess: invalidate,
  })
}
