import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/services/api'
import { call } from '@/services/http'
import type { PortalAccess, PublicTracking, TrackingLink } from '@/types/portal'

export function usePublicTracking(token: string) {
  return useQuery({
    queryKey: ['public-tracking', token],
    // No auth needed; the token is the only key.
    queryFn: () => call(api.get<PublicTracking>(`/tracking/${encodeURIComponent(token)}/`)),
    retry: false,
  })
}

export function useShipmentTrackingLink(shipmentId: number) {
  const queryClient = useQueryClient()
  const key = ['shipments', shipmentId, 'tracking-link']
  const url = `/shipments/${shipmentId}/tracking-link/`
  const link = useQuery({ queryKey: key, queryFn: () => call(api.get<TrackingLink>(url)) })
  const create = useMutation({
    mutationFn: () => call(api.post<TrackingLink>(url)),
    onSuccess: (data) => queryClient.setQueryData(key, data),
  })
  const revoke = useMutation({
    mutationFn: () => call(api.delete<void>(url)),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: key }),
  })
  return { link, create, revoke }
}

export function usePortalAccess(customerId: number) {
  const queryClient = useQueryClient()
  const key = ['customers', customerId, 'portal-access']
  const base = `/customers/${customerId}/portal-access/`
  const refresh = () => void queryClient.invalidateQueries({ queryKey: key })
  const access = useQuery({ queryKey: key, queryFn: () => call(api.get<PortalAccess>(base)) })
  const invite = useMutation({
    mutationFn: (email: string) => call(api.post<PortalAccess>(base, { email })),
    onSuccess: (data) => queryClient.setQueryData(key, data),
  })
  const revokeMember = useMutation({
    mutationFn: (memberId: number) => call(api.delete<void>(`${base}members/${memberId}/`)),
    onSuccess: refresh,
  })
  const revokeInvitation = useMutation({
    mutationFn: (invitationId: number) => call(api.delete<void>(`${base}invitations/${invitationId}/`)),
    onSuccess: refresh,
  })
  return { access, invite, revokeMember, revokeInvitation }
}
