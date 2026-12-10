import type { FieldErrors, UseFormRegister } from 'react-hook-form'

import { TextField } from '@/components/ui/Field'

import type { MeasurementInput } from './schema'

export function MeasurementFields({
  register,
  errors,
}: {
  register: UseFormRegister<MeasurementInput>
  errors: FieldErrors<MeasurementInput>
}) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      <TextField label="Вес, кг" inputMode="decimal" {...register('weight_kg')} error={errors.weight_kg?.message} />
      <TextField label="Длина, см" inputMode="decimal" {...register('length_cm')} error={errors.length_cm?.message} />
      <TextField label="Ширина, см" inputMode="decimal" {...register('width_cm')} error={errors.width_cm?.message} />
      <TextField label="Высота, см" inputMode="decimal" {...register('height_cm')} error={errors.height_cm?.message} />
    </div>
  )
}
