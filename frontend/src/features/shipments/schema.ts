import { z } from 'zod'

const decimal = (label: string, { required = false, positive = false } = {}) =>
  z
    .string()
    .trim()
    .refine((v) => (required ? v !== '' : true), `Укажите ${label}`)
    .refine((v) => v === '' || /^\d+([.,]\d+)?$/.test(v), 'Введите число')
    .refine((v) => v === '' || !positive || Number(v.replace(',', '.')) > 0, 'Должно быть больше 0')
    .transform((v) => (v === '' ? null : v.replace(',', '.')))

export const shipmentSchema = z
  .object({
    customer: z.string().min(1, 'Выберите клиента'),
    description: z.string().trim().min(2, 'Опишите груз').max(300),
    cargo_type: z.enum(['GENERAL', 'FRAGILE', 'DOCUMENTS', 'ELECTRONICS', 'TEXTILE', 'FOOD', 'DANGEROUS', 'OTHER']),
    sender_name: z.string().trim().min(2, 'Введите отправителя').max(200),
    sender_phone: z.string().trim().max(32),
    recipient_name: z.string().trim().min(2, 'Введите получателя').max(200),
    recipient_phone: z.string().trim().regex(/^[+\d\s()-]{7,}$/, 'Введите телефон получателя'),
    recipient_address: z.string().trim().max(300),
    origin_country: z.enum(['KG', 'KZ', 'UZ', 'TJ', 'RU', 'CN', 'TR']),
    origin_city: z.string().trim().min(2, 'Введите город').max(100),
    destination_country: z.enum(['KG', 'KZ', 'UZ', 'TJ', 'RU', 'CN', 'TR']),
    destination_city: z.string().trim().min(2, 'Введите город').max(100),
    weight_kg: decimal('вес', { required: true }),
    length_cm: decimal('длину', { positive: true }),
    width_cm: decimal('ширину', { positive: true }),
    height_cm: decimal('высоту', { positive: true }),
    pieces: z.string().regex(/^[1-9]\d*$/, 'Минимум 1 место'),
    price: decimal('стоимость'),
    currency: z.enum(['KGS', 'KZT', 'UZS', 'USD', 'CNY']),
    planned_delivery_date: z.string(),
    notes: z.string().max(2000),
  })
  .refine((v) => [v.length_cm, v.width_cm, v.height_cm].every((d) => d === null) || [v.length_cm, v.width_cm, v.height_cm].every((d) => d !== null), {
    path: ['length_cm'],
    message: 'Укажите все три размера или ни одного',
  })

export type ShipmentFormInput = z.input<typeof shipmentSchema>
export type ShipmentFormOutput = z.output<typeof shipmentSchema>

/** Live volume preview, same formula as the backend: L × W × H (cm) / 1 000 000 = m³. */
export function previewVolume(l: string, w: string, h: string): string | null {
  const nums = [l, w, h].map((v) => Number(String(v).replace(',', '.')))
  if (nums.some((n) => !n || n <= 0)) return null
  return ((nums[0] * nums[1] * nums[2]) / 1_000_000).toFixed(3)
}
