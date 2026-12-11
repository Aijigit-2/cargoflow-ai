import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/services/api'
import { call } from '@/services/http'
import type { Paginated } from '@/types/api'
import type { AppNotification } from '@/types/notifications'

const KEY = ['notifications']

export function useUnreadCount() {
  return useQuery({
    queryKey: [...KEY, 'unread'],
    queryFn: () => call(api.get<{ unread: number }>('/notifications/unread-count/')),
    refetchInterval: 30_000,
    refetchIntervalInBackground: false,
  })
}

export function useNotifications(onlyUnread: boolean, page: number) {
  return useQuery({
    queryKey: [...KEY, 'list', onlyUnread, page],
    queryFn: () =>
      call(
        api.get<Paginated<AppNotification>>('/notifications/', {
          params: { page, page_size: 20, ...(onlyUnread ? { read_at__isnull: true } : {}) },
        }),
      ),
  })
}

export function useMarkRead() {
  const queryClient = useQueryClient()
  const onSuccess = (data: { unread: number }) => {
    queryClient.setQueryData([...KEY, 'unread'], data)
    void queryClient.invalidateQueries({ queryKey: [...KEY, 'list'] })
  }
  return {
    one: useMutation({ mutationFn: (id: number) => call(api.post<{ unread: number }>(`/notifications/${id}/read/`)), onSuccess }),
    all: useMutation({ mutationFn: () => call(api.post<{ unread: number }>('/notifications/read-all/')), onSuccess }),
  }
}

export function useEmailPreference() {
  const queryClient = useQueryClient()
  const key = [...KEY, 'preferences']
  const pref = useQuery({ queryKey: key, queryFn: () => call(api.get<{ email_enabled: boolean }>('/notifications/preferences/')) })
  const update = useMutation({
    mutationFn: (email_enabled: boolean) =>
      call(api.patch<{ email_enabled: boolean }>('/notifications/preferences/', { email_enabled })),
    onSuccess: (data) => queryClient.setQueryData(key, data),
  })
  return { pref, update }
}
