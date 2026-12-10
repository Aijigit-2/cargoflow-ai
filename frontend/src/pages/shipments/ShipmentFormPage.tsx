import type { ComponentProps } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { Controller, useForm, useWatch } from 'react-hook-form'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ErrorState } from '@/components/ui/ErrorState'
import { SelectField, TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { useAuth } from '@/features/auth/AuthContext'
import { RequireRole } from '@/features/auth/RequireAuth'
import { CustomerPicker } from '@/features/customers/CustomerPicker'
import { useSaveShipment, useShipment } from '@/features/shipments/api'
import { previewVolume, type ShipmentFormInput, type ShipmentFormOutput, shipmentSchema } from '@/features/shipments/schema'
import { type CargoType, cargoTypeLabels, countryLabels, currencies, type RouteCountry, type Shipment } from '@/types/shipments'
import { applyApiErrors } from '@/utils/formErrors'

const fieldNames = Object.keys(shipmentSchema.shape) as (keyof ShipmentFormInput)[]

function toFormValues(s?: Shipment, customer?: string | null, defaultCurrency = 'KGS'): ShipmentFormInput {
  return {
    customer: s ? String(s.customer) : (customer ?? ''),
    description: s?.description ?? '',
    cargo_type: s?.cargo_type ?? 'GENERAL',
    sender_name: s?.sender_name ?? '',
    sender_phone: s?.sender_phone ?? '',
    recipient_name: s?.recipient_name ?? '',
    recipient_phone: s?.recipient_phone ?? '',
    recipient_address: s?.recipient_address ?? '',
    origin_country: s?.origin_country ?? 'CN',
    origin_city: s?.origin_city ?? '',
    destination_country: s?.destination_country ?? 'KG',
    destination_city: s?.destination_city ?? '',
    weight_kg: s?.weight_kg ?? '',
    length_cm: s?.length_cm ?? '',
    width_cm: s?.width_cm ?? '',
    height_cm: s?.height_cm ?? '',
    pieces: String(s?.pieces ?? 1),
    price: s?.price ?? '',
    currency: (s?.currency ?? defaultCurrency) as ShipmentFormInput['currency'],
    planned_delivery_date: s?.planned_delivery_date ?? '',
    notes: s?.notes ?? '',
  }
}

export function ShipmentFormPage() {
  const id = Number(useParams().id) || undefined
  const shipment = useShipment(id ?? 0)
  if (id && shipment.isPending) return <Spinner />
  if (id && shipment.isError) return <ErrorState message={shipment.error.message} />
  return (
    <RequireRole roles={['OWNER', 'MANAGER']}>
      <ShipmentForm shipment={id ? shipment.data : undefined} />
    </RequireRole>
  )
}

function ShipmentForm({ shipment }: { shipment?: Shipment }) {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const { membership } = useAuth()
  const save = useSaveShipment()
  const [formError, setFormError] = useState<string | null>(null)
  const locked = shipment?.has_packages ?? false
  const {
    register,
    handleSubmit,
    control,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<ShipmentFormInput, unknown, ShipmentFormOutput>({
    resolver: zodResolver(shipmentSchema),
    defaultValues: toFormValues(shipment, params.get('customer')),
  })
  const [length, width, height] = useWatch({ control, name: ['length_cm', 'width_cm', 'height_cm'] })
  const volume = previewVolume(length, width, height)
  const canSeePrice = membership?.role !== 'WAREHOUSE'

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    const body = {
      ...values,
      customer: Number(values.customer),
      pieces: Number(values.pieces),
      planned_delivery_date: values.planned_delivery_date || null,
      ...(locked ? { weight_kg: undefined, length_cm: undefined, width_cm: undefined, height_cm: undefined, pieces: undefined } : {}),
    }
    try {
      const saved = await save.mutateAsync({ id: shipment?.id, ...body } as never)
      navigate(`/shipments/${saved.id}`, { replace: Boolean(shipment) })
    } catch (error) {
      setFormError(applyApiErrors(error, fieldNames, setError))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="mx-auto max-w-4xl space-y-6">
      <header>
        <Link to={shipment ? `/shipments/${shipment.id}` : '/shipments'} className="text-sm text-muted hover:text-text">
          ← Назад
        </Link>
        <h1 className="mt-1 text-2xl font-semibold">
          {shipment ? `Груз ${shipment.tracking_number}` : 'Новый груз'}
        </h1>
      </header>
      <FormAlert message={formError} />

      <Card title="Клиент и груз">
        <div className="space-y-3">
          <Controller
            control={control}
            name="customer"
            render={({ field }) => <CustomerPicker value={field.value} onChange={field.onChange} error={errors.customer?.message} />}
          />
          <div className="grid gap-3 sm:grid-cols-[2fr_1fr]">
            <TextField label="Описание груза" {...register('description')} error={errors.description?.message} />
            <SelectField label="Тип груза" {...register('cargo_type')}>
              {(Object.keys(cargoTypeLabels) as CargoType[]).map((t) => (
                <option key={t} value={t}>
                  {cargoTypeLabels[t]}
                </option>
              ))}
            </SelectField>
          </div>
        </div>
      </Card>

      <Card title="Отправитель и получатель">
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField label="Отправитель" {...register('sender_name')} error={errors.sender_name?.message} />
          <TextField label="Телефон отправителя" type="tel" {...register('sender_phone')} error={errors.sender_phone?.message} />
          <TextField label="Получатель" {...register('recipient_name')} error={errors.recipient_name?.message} />
          <TextField label="Телефон получателя" type="tel" {...register('recipient_phone')} error={errors.recipient_phone?.message} />
        </div>
        <TextField className="mt-3" label="Адрес получателя" {...register('recipient_address')} error={errors.recipient_address?.message} />
      </Card>

      <Card title="Маршрут">
        <div className="grid gap-3 sm:grid-cols-4">
          <CountrySelect label="Страна отправления" {...register('origin_country')} />
          <TextField label="Город отправления" {...register('origin_city')} error={errors.origin_city?.message} />
          <CountrySelect label="Страна назначения" {...register('destination_country')} />
          <TextField label="Город назначения" {...register('destination_city')} error={errors.destination_city?.message} />
        </div>
        <TextField className="mt-3 sm:w-60" label="Плановая дата доставки" type="date" {...register('planned_delivery_date')} />
      </Card>

      <Card title="Вес и размеры">
        {locked && (
          <p className="mb-3 text-sm text-muted">Вес, размеры и количество мест считаются по местам груза — меняйте их в карточке груза.</p>
        )}
        <fieldset disabled={locked} className="grid gap-3 sm:grid-cols-5">
          <TextField label="Вес, кг" inputMode="decimal" {...register('weight_kg')} error={errors.weight_kg?.message} />
          <TextField label="Длина, см" inputMode="decimal" {...register('length_cm')} error={errors.length_cm?.message} />
          <TextField label="Ширина, см" inputMode="decimal" {...register('width_cm')} error={errors.width_cm?.message} />
          <TextField label="Высота, см" inputMode="decimal" {...register('height_cm')} error={errors.height_cm?.message} />
          <TextField label="Мест" inputMode="numeric" {...register('pieces')} error={errors.pieces?.message} />
        </fieldset>
        <p className="mt-2 text-sm text-muted">Объём: {volume ? `${volume} м³` : '— (укажите все три размера)'}</p>
      </Card>

      {canSeePrice && (
        <Card title="Стоимость перевозки">
          <div className="grid gap-3 sm:grid-cols-[1fr_140px]">
            <TextField label="Сумма" inputMode="decimal" {...register('price')} error={errors.price?.message} />
            <SelectField label="Валюта" {...register('currency')}>
              {currencies.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </SelectField>
          </div>
        </Card>
      )}

      <Card title="Внутреннее примечание">
        <TextField label="Видно только сотрудникам" {...register('notes')} error={errors.notes?.message} />
      </Card>

      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={() => navigate(-1)}>
          Отмена
        </Button>
        <Button type="submit" loading={isSubmitting}>
          {shipment ? 'Сохранить' : 'Создать груз'}
        </Button>
      </div>
    </form>
  )
}

function CountrySelect({ label, ...rest }: { label: string } & Omit<ComponentProps<typeof SelectField>, 'label'>) {
  return (
    <SelectField label={label} {...rest}>
      {(Object.keys(countryLabels) as RouteCountry[]).map((c) => (
        <option key={c} value={c}>
          {countryLabels[c]}
        </option>
      ))}
    </SelectField>
  )
}
