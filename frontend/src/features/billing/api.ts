import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useAuth } from '@/features/auth/AuthContext'
import { api } from '@/services/api'
import { call } from '@/services/http'
import type { Paginated } from '@/types/api'
import type { Invoice, Plan, PlanFeature, Subscription } from '@/types/billing'

const KEY = ['billing']

/** The company's plan and state. Staff only; the organization header comes from the API client. */
export function useSubscription() {
  const { membership } = useAuth()
  const isStaff = !!membership && membership.role !== 'CLIENT'
  return useQuery({
    queryKey: [...KEY, 'subscription', membership?.organization_slug],
    queryFn: () => call(api.get<Subscription>('/billing/subscription/')),
    enabled: isStaff,
    staleTime: 60_000,
  })
}

/** true/false once the plan is known; undefined while loading (callers keep showing the feature then). */
export function useFeature(feature: PlanFeature): boolean | undefined {
  const { data } = useSubscription()
  if (!data) return undefined
  return data.is_working && data.plan[feature]
}

export function usePlans() {
  return useQuery({ queryKey: [...KEY, 'plans'], queryFn: () => call(api.get<Plan[]>('/billing/plans/')), staleTime: 300_000 })
}

export function useInvoices(page: number) {
  return useQuery({
    queryKey: [...KEY, 'invoices', page],
    queryFn: () => call(api.get<Paginated<Invoice>>('/billing/invoices/', { params: { page } })),
  })
}

export function useRequestPlan() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (plan: string) => call(api.post<Subscription>('/billing/request-change/', { plan })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [...KEY, 'subscription'] }),
  })
}
