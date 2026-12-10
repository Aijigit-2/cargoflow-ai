import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useAuth } from '@/features/auth/AuthContext'
import { api } from '@/services/api'
import { call, cleanParams } from '@/services/http'
import type { Paginated } from '@/types/api'
import type { PortalMe, PortalShipment, PortalShipmentListItem, TrackingLink } from '@/types/portal'
import type { ShipmentStatus } from '@/types/shipments'

/** Portal requests always act as the client company, even if the user is also staff elsewhere. */
function usePortalHeaders() {
  const { clientMembership } = useAuth()
  return { 'X-Organization': clientMembership?.organization_slug ?? '' }
}

export function usePortalMe() {
  const headers = usePortalHeaders()
  return useQuery({
    queryKey: ['portal', 'me'],
    queryFn: () => call(api.get<PortalMe>('/portal/me/', { headers })),
  })
}

export interface PortalQuery {
  search?: string
  status?: ShipmentStatus
  page?: number
}

export function usePortalShipments(query: PortalQuery) {
  const headers = usePortalHeaders()
  return useQuery({
    queryKey: ['portal', 'shipments', query],
    queryFn: () =>
      call(
        api.get<Paginated<PortalShipmentListItem>>('/portal/shipments/', {
          headers,
          params: cleanParams({ ...query, page_size: 20 }),
        }),
      ),
    placeholderData: keepPreviousData,
  })
}

export function usePortalShipment(trackingNumber: string) {
  const headers = usePortalHeaders()
  return useQuery({
    queryKey: ['portal', 'shipments', trackingNumber],
    queryFn: () => call(api.get<PortalShipment>(`/portal/shipments/${trackingNumber}/`, { headers })),
  })
}

export function usePortalTrackingLink(trackingNumber: string) {
  const headers = usePortalHeaders()
  const queryClient = useQueryClient()
  const key = ['portal', 'shipments', trackingNumber, 'link']
  const link = useQuery({
    queryKey: key,
    queryFn: () => call(api.get<TrackingLink>(`/portal/shipments/${trackingNumber}/tracking-link/`, { headers })),
  })
  const create = useMutation({
    mutationFn: () => call(api.post<TrackingLink>(`/portal/shipments/${trackingNumber}/tracking-link/`, null, { headers })),
    onSuccess: (data) => queryClient.setQueryData(key, data),
  })
  return { link, create }
}

export function useOpenPortalDocument(trackingNumber: string) {
  const headers = usePortalHeaders()
  return useMutation({
    mutationFn: async (documentId: number) => {
      const { url } = await call(
        api.get<{ url: string }>(`/portal/shipments/${trackingNumber}/documents/${documentId}/file/`, { headers }),
      )
      window.open(url, '_blank', 'noopener,noreferrer')
    },
  })
}
