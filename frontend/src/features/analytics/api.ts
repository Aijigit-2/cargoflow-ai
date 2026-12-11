import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router'

import { api } from '@/services/api'
import { downloadFile } from '@/services/download'
import { call, cleanParams } from '@/services/http'
import type { Dashboard, PeriodName, PeriodQuery, Report } from '@/types/analytics'

const NAMES: PeriodName[] = ['today', 'week', 'month', 'custom']

/** The period lives in the URL (?period=week or ?period=custom&date_from=…&date_to=…). */
export function usePeriod() {
  const [params, setParams] = useSearchParams()
  const raw = params.get('period') as PeriodName | null
  const period: PeriodQuery = {
    period: raw && NAMES.includes(raw) ? raw : 'month',
    date_from: params.get('date_from') ?? undefined,
    date_to: params.get('date_to') ?? undefined,
  }
  const setPeriod = (next: PeriodQuery) =>
    setParams(cleanParams({ ...next }) as Record<string, string>, { replace: true })
  return { period, setPeriod }
}

function ready(query: PeriodQuery) {
  return query.period !== 'custom' || Boolean(query.date_from && query.date_to)
}

export function useDashboard(query: PeriodQuery) {
  return useQuery({
    queryKey: ['analytics', 'dashboard', query],
    queryFn: () => call(api.get<Dashboard>('/analytics/dashboard/', { params: cleanParams({ ...query }) })),
    enabled: ready(query),
    placeholderData: keepPreviousData,
  })
}

export function useReport(query: PeriodQuery) {
  return useQuery({
    queryKey: ['analytics', 'report', query],
    queryFn: () => call(api.get<Report>('/analytics/report/', { params: cleanParams({ ...query }) })),
    enabled: ready(query),
    placeholderData: keepPreviousData,
  })
}

export function downloadShipmentsCsv(query: PeriodQuery, from: string, to: string) {
  const search = new URLSearchParams(cleanParams({ ...query }) as Record<string, string>).toString()
  return downloadFile(`/analytics/shipments.csv?${search}`, `shipments_${from}_${to}.csv`)
}
