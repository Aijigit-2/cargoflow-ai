import { z } from 'zod'

import type { Trip } from '@/types/trips'

const countries = ['KG', 'KZ', 'UZ', 'TJ', 'RU', 'CN', 'TR'] as const
const optionalLimit = z
  .string()
  .trim()
  .refine((v) => v === '' || (/^\d+([.,]\d+)?$/.test(v) && Number(v.replace(',', '.')) > 0), 'Число больше 0')
  .transform((v) => (v === '' ? null : v.replace(',', '.')))
const localDateTime = z.string().refine((v) => v === '' || !Number.isNaN(Date.parse(v)), 'Неверная дата')

export const tripSchema = z
  .object({
    origin_country: z.enum(countries),
    origin_city: z.string().trim().min(1, 'Укажите город').max(100),
    destination_country: z.enum(countries),
    destination_city: z.string().trim().min(1, 'Укажите город').max(100),
    planned_departure_at: localDateTime.refine((v) => v !== '', 'Укажите дату отправления'),
    planned_arrival_at: localDateTime,
    carrier_name: z.string().trim().max(200),
    vehicle_number: z.string().trim().max(32),
    trailer_number: z.string().trim().max(32),
    driver_name: z.string().trim().max(200),
    driver_phone: z.string().trim().max(32),
    max_weight_kg: optionalLimit,
    max_volume_m3: optionalLimit,
    notes: z.string().max(2000),
  })
  .superRefine((v, ctx) => {
    if (v.planned_arrival_at && Date.parse(v.planned_arrival_at) < Date.parse(v.planned_departure_at)) {
      ctx.addIssue({ code: 'custom', path: ['planned_arrival_at'], message: 'Прибытие раньше отправления' })
    }
  })
  .transform((v) => ({
    ...v,
    // datetime-local is the user's local time; the API stores UTC.
    planned_departure_at: new Date(v.planned_departure_at).toISOString(),
    planned_arrival_at: v.planned_arrival_at ? new Date(v.planned_arrival_at).toISOString() : null,
  }))

export type TripFormInput = z.input<typeof tripSchema>
export type TripFormOutput = z.output<typeof tripSchema>

/** ISO string → value for <input type="datetime-local"> in the user's time zone. */
export function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return ''
  const date = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function toTripFormValues(trip?: Trip): TripFormInput {
  return {
    origin_country: trip?.origin_country ?? 'KG',
    origin_city: trip?.origin_city ?? 'Бишкек',
    destination_country: trip?.destination_country ?? 'KZ',
    destination_city: trip?.destination_city ?? '',
    planned_departure_at: toLocalInput(trip?.planned_departure_at),
    planned_arrival_at: toLocalInput(trip?.planned_arrival_at),
    carrier_name: trip?.carrier_name ?? '',
    vehicle_number: trip?.vehicle_number ?? '',
    trailer_number: trip?.trailer_number ?? '',
    driver_name: trip?.driver_name ?? '',
    driver_phone: trip?.driver_phone ?? '',
    max_weight_kg: trip?.max_weight_kg ?? '',
    max_volume_m3: trip?.max_volume_m3 ?? '',
    notes: trip?.notes ?? '',
  }
}
