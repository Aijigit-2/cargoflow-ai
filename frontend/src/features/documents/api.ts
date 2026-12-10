import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/services/api'
import { call, cleanParams } from '@/services/http'
import type { Paginated } from '@/types/api'
import type { CargoDocument, DocumentListItem, DocumentStatus, DocumentType } from '@/types/documents'

const BUSY: DocumentStatus[] = ['QUEUED', 'PROCESSING']

export interface DocumentQuery {
  search?: string
  status?: DocumentStatus[]
  shipment?: number
  page?: number
}

export function useDocuments(query: DocumentQuery) {
  return useQuery({
    queryKey: ['documents', 'list', query],
    queryFn: () =>
      call(
        api.get<Paginated<DocumentListItem>>('/documents/', {
          params: cleanParams({ ...query, page_size: 25 }),
          paramsSerializer: { indexes: null },
        }),
      ),
    placeholderData: keepPreviousData,
    // OCR runs in the background: poll while something is still being processed.
    refetchInterval: (q) => (q.state.data?.results.some((d) => BUSY.includes(d.status)) ? 3000 : false),
  })
}

export function useDocument(id: number) {
  return useQuery({
    queryKey: ['documents', id],
    queryFn: () => call(api.get<CargoDocument>(`/documents/${id}/`)),
    enabled: id > 0,
    refetchInterval: (q) => (q.state.data && BUSY.includes(q.state.data.status) ? 2000 : false),
  })
}

function useInvalidate() {
  const queryClient = useQueryClient()
  return () => {
    void queryClient.invalidateQueries({ queryKey: ['documents'] })
    void queryClient.invalidateQueries({ queryKey: ['shipments'] })
  }
}

export function useUploadDocument() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: ({ file, shipment }: { file: File; shipment?: number }) => {
      const form = new FormData()
      form.append('file', file)
      if (shipment) form.append('shipment', String(shipment))
      return call(api.post<CargoDocument>('/documents/', form, { timeout: 60_000 }))
    },
    onSuccess: invalidate,
  })
}

export interface ConfirmBody {
  doc_type: DocumentType
  action: 'create' | 'attach'
  shipment?: Record<string, unknown>
  shipment_id?: number
  comment?: string
}

export function useDocumentAction(id: number) {
  const invalidate = useInvalidate()
  return {
    confirm: useMutation({
      mutationFn: (body: ConfirmBody) => call(api.post<CargoDocument>(`/documents/${id}/confirm/`, body)),
      onSuccess: invalidate,
    }),
    reject: useMutation({
      mutationFn: (comment: string) => call(api.post<CargoDocument>(`/documents/${id}/reject/`, { comment })),
      onSuccess: invalidate,
    }),
    reprocess: useMutation({
      mutationFn: () => call(api.post<CargoDocument>(`/documents/${id}/reprocess/`)),
      onSuccess: invalidate,
    }),
    remove: useMutation({
      mutationFn: () => call(api.delete<void>(`/documents/${id}/`)),
      onSuccess: invalidate,
    }),
  }
}

/** Share (or stop sharing) a document's original with the shipment's client in the portal. */
export function useDocumentVisibility() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: ({ id, visible }: { id: number; visible: boolean }) =>
      call(api.post<CargoDocument>(`/documents/${id}/visibility/`, { visible_to_client: visible })),
    onSuccess: invalidate,
  })
}

export async function openOriginal(id: number) {
  const { url } = await call(api.get<{ url: string; expires_in: number }>(`/documents/${id}/file/`))
  window.open(url, '_blank', 'noopener,noreferrer')
}
