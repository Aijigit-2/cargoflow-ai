import { z } from 'zod'

const decimal = /^\d+([.,]\d+)?$/
const optionalPositive = z
  .string()
  .trim()
  .refine((v) => v === '' || (decimal.test(v) && Number(v.replace(',', '.')) > 0), 'Число больше 0')
  .transform((v) => (v === '' ? null : v.replace(',', '.')))

export const measurementSchema = z
  .object({
    weight_kg: z
      .string()
      .trim()
      .refine((v) => v === '' || decimal.test(v), 'Укажите вес числом')
      .transform((v) => (v === '' ? null : v.replace(',', '.'))),
    length_cm: optionalPositive,
    width_cm: optionalPositive,
    height_cm: optionalPositive,
    comment: z.string().max(500),
  })
  .superRefine((v, ctx) => {
    const dims = [v.length_cm, v.width_cm, v.height_cm]
    if (dims.some((d) => d !== null) && dims.some((d) => d === null)) {
      ctx.addIssue({ code: 'custom', path: ['length_cm'], message: 'Укажите все три размера или ни одного' })
    }
  })

export type MeasurementInput = z.input<typeof measurementSchema>
export type MeasurementOutput = z.output<typeof measurementSchema>

export const emptyMeasurement: MeasurementInput = { weight_kg: '', length_cm: '', width_cm: '', height_cm: '', comment: '' }

/** Drop empty measurement fields so the backend does not overwrite them with null. */
export function compactMeasurement(values: MeasurementOutput) {
  return Object.fromEntries(Object.entries(values).filter(([, v]) => v !== null && v !== '')) as Partial<MeasurementOutput>
}
