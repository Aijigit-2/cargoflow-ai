import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, toApiError } from '@/services/api'
import type { Paginated } from '@/types/api'
import type { StaffRole } from '@/types/auth'

export interface Member {
  id: number
  email: string
  full_name: string
  phone: string
  role: StaffRole
  is_active: boolean
  created_at: string
}

export interface Invitation {
  id: number
  email: string
  role: StaffRole
  invite_url: string | null
  invited_by_email: string | null
  expires_at: string
  accepted_at: string | null
  revoked_at: string | null
}

async function call<T>(request: Promise<{ data: T }>): Promise<T> {
  try {
    return (await request).data
  } catch (error) {
    throw toApiError(error)
  }
}

export function useMembers() {
  return useQuery({
    queryKey: ['members'],
    queryFn: () => call(api.get<Paginated<Member>>('/organizations/members/', { params: { page_size: 100 } })),
  })
}

export function useOpenInvitations(enabled: boolean) {
  return useQuery({
    queryKey: ['invitations', 'open'],
    queryFn: () => call(api.get<Paginated<Invitation>>('/organizations/invitations/', { params: { status: 'open' } })),
    enabled,
  })
}

export function useUpdateMember() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...patch }: { id: number; role?: StaffRole; is_active?: boolean }) =>
      call(api.patch<Member>(`/organizations/members/${id}/`, patch)),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['members'] }),
  })
}

export function useCreateInvitation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (body: { email: string; role: StaffRole }) =>
      call(api.post<Invitation>('/organizations/invitations/', body)),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['invitations'] }),
  })
}

export function useRevokeInvitation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => call(api.post<void>(`/organizations/invitations/${id}/revoke/`)),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['invitations'] }),
  })
}
