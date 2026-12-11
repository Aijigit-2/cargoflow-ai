import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/services/api'
import { call, cleanParams } from '@/services/http'
import type { Paginated } from '@/types/api'
import type { Customer, CustomerInput } from '@/types/customers'

export interface CustomerQuery {
  search?: string
  page?: number
  page_size?: number
  is_active?: boolean
}

export function useCustomers(query: CustomerQuery) {
  return useQuery({
    queryKey: ['customers', query],
    queryFn: () => call(api.get<Paginated<Customer>>('/customers/', { params: cleanParams({ ...query }) })),
    placeholderData: keepPreviousData,
  })
}

export function useCustomer(id: number) {
  return useQuery({
    queryKey: ['customers', id],
    queryFn: () => call(api.get<Customer>(`/customers/${id}/`)),
    enabled: Number.isInteger(id) && id > 0,
  })
}

export function useSaveCustomer() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: Partial<CustomerInput> & { id?: number }) =>
      call(id ? api.patch<Customer>(`/customers/${id}/`, body) : api.post<Customer>('/customers/', body)),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['customers'] }),
  })
}

export function useDeleteCustomer() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => call(api.delete<void>(`/customers/${id}/`)),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['customers'] }),
  })
}
