import { toLocalInput, toTripFormValues, tripSchema } from './schema'

test('local date-time is sent as UTC and arrival cannot precede departure', () => {
  const values = { ...toTripFormValues(), destination_city: 'Алматы', planned_departure_at: '2026-12-11T09:00' }
  const parsed = tripSchema.parse(values)
  expect(parsed.planned_departure_at).toBe(new Date('2026-12-11T09:00').toISOString())
  expect(parsed.planned_arrival_at).toBeNull()
  expect(parsed.max_weight_kg).toBeNull()

  const bad = tripSchema.safeParse({ ...values, planned_arrival_at: '2026-12-10T09:00' })
  expect(bad.success).toBe(false)
  expect(toLocalInput(parsed.planned_departure_at)).toBe('2026-12-11T09:00')
})
