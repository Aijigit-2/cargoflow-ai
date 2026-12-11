import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ErrorState } from '@/components/ui/ErrorState'
import { SelectField, TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { RequireRole } from '@/features/auth/RequireAuth'
import { useSaveTrip, useTrip } from '@/features/trips/api'
import { type TripFormInput, type TripFormOutput, toTripFormValues, tripSchema } from '@/features/trips/schema'
import { countryLabels, type RouteCountry } from '@/types/shipments'
import type { Trip } from '@/types/trips'
import { applyApiErrors } from '@/utils/formErrors'

const fieldNames = Object.keys(toTripFormValues()) as (keyof TripFormInput)[]

export function TripFormPage() {
  const id = Number(useParams().id) || undefined
  const trip = useTrip(id ?? 0)
  if (id && trip.isPending) return <Spinner />
  if (id && trip.isError) return <ErrorState message={trip.error.message} />
  return (
    <RequireRole roles={['OWNER', 'MANAGER', 'DISPATCHER']}>
      <TripForm trip={id ? trip.data : undefined} />
    </RequireRole>
  )
}

function TripForm({ trip }: { trip?: Trip }) {
  const navigate = useNavigate()
  const save = useSaveTrip()
  const [formError, setFormError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<TripFormInput, unknown, TripFormOutput>({ resolver: zodResolver(tripSchema), defaultValues: toTripFormValues(trip) })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      const saved = await save.mutateAsync({ id: trip?.id, ...values })
      navigate(`/trips/${saved.id}`, { replace: Boolean(trip) })
    } catch (error) {
      setFormError(applyApiErrors(error, fieldNames, setError))
    }
  })

  const countryOptions = (Object.keys(countryLabels) as RouteCountry[]).map((c) => (
    <option key={c} value={c}>
      {countryLabels[c]}
    </option>
  ))

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <header>
        <Link to={trip ? `/trips/${trip.id}` : '/trips'} className="text-sm text-muted hover:text-text">
          ← {trip ? trip.number : 'Рейсы'}
        </Link>
        <h1 className="mt-1 text-2xl font-semibold">{trip ? `Рейс ${trip.number}` : 'Новый рейс'}</h1>
      </header>
      <form onSubmit={onSubmit} noValidate className="space-y-6">
        <FormAlert message={formError} />
        <Card title="Маршрут и время">
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField label="Страна отправления" {...register('origin_country')}>
              {countryOptions}
            </SelectField>
            <TextField label="Город отправления" {...register('origin_city')} error={errors.origin_city?.message} />
            <SelectField label="Страна назначения" {...register('destination_country')}>
              {countryOptions}
            </SelectField>
            <TextField label="Город назначения" {...register('destination_city')} error={errors.destination_city?.message} />
            <TextField label="Плановое отправление" type="datetime-local" {...register('planned_departure_at')} error={errors.planned_departure_at?.message} />
            <TextField label="Плановое прибытие" type="datetime-local" {...register('planned_arrival_at')} error={errors.planned_arrival_at?.message} />
          </div>
        </Card>
        <Card title="Транспорт">
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField label="Перевозчик" {...register('carrier_name')} error={errors.carrier_name?.message} />
            <TextField label="Госномер машины" {...register('vehicle_number')} error={errors.vehicle_number?.message} />
            <TextField label="Прицеп" {...register('trailer_number')} error={errors.trailer_number?.message} />
            <TextField label="Водитель" {...register('driver_name')} error={errors.driver_name?.message} />
            <TextField label="Телефон водителя" type="tel" {...register('driver_phone')} error={errors.driver_phone?.message} />
            <div />
            <TextField label="Грузоподъёмность, кг" inputMode="decimal" {...register('max_weight_kg')} error={errors.max_weight_kg?.message} />
            <TextField label="Объём кузова, м³" inputMode="decimal" {...register('max_volume_m3')} error={errors.max_volume_m3?.message} />
          </div>
          <div className="mt-4">
            <label htmlFor="trip-notes" className="mb-1 block text-sm font-medium">
              Примечание
            </label>
            <textarea id="trip-notes" rows={3} {...register('notes')} className="block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm" />
          </div>
        </Card>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => navigate(-1)}>
            Отмена
          </Button>
          <Button type="submit" loading={isSubmitting}>
            {trip ? 'Сохранить' : 'Создать рейс'}
          </Button>
        </div>
      </form>
    </div>
  )
}
