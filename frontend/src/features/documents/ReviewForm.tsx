import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { useNavigate } from 'react-router'

import { Button } from '@/components/ui/Button'
import { SelectField, TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { CustomerPicker } from '@/features/customers/CustomerPicker'
import { type ShipmentFormInput, type ShipmentFormOutput, shipmentSchema } from '@/features/shipments/schema'
import { ApiError } from '@/services/api'
import { type CargoDocument, type DocumentType, documentTypeLabels, type ExtractedField } from '@/types/documents'
import { countryLabels, type RouteCountry } from '@/types/shipments'
import { applyApiErrors } from '@/utils/formErrors'

import { useDocumentAction } from './api'
import { Confidence } from './DocumentStatusBadge'

// Only these document fields map to shipment fields. The invoice total is the value of the goods,
// not the transport price, so it is never copied into the shipment.
const FIELD_MAP: Record<string, keyof ShipmentFormInput> = {
  gross_weight_kg: 'weight_kg',
  pieces: 'pieces',
  sender_name: 'sender_name',
  recipient_name: 'recipient_name',
  recipient_phone: 'recipient_phone',
}

function initialValues(doc: CargoDocument): ShipmentFormInput {
  const values: ShipmentFormInput = {
    customer: '',
    description: '',
    cargo_type: 'GENERAL',
    sender_name: '',
    sender_phone: '',
    recipient_name: '',
    recipient_phone: '',
    recipient_address: '',
    origin_country: 'CN',
    origin_city: '',
    destination_country: 'KG',
    destination_city: '',
    weight_kg: '',
    length_cm: '',
    width_cm: '',
    height_cm: '',
    pieces: '1',
    price: '',
    currency: 'KGS',
    planned_delivery_date: '',
    notes: `Создан по документу «${doc.original_name}» после проверки.`,
  }
  for (const field of doc.extracted_fields) {
    const target = FIELD_MAP[field.name]
    if (!target) continue
    values[target] = (target === 'pieces' ? String(parseInt(field.value, 10) || 1) : field.value) as never
  }
  return values
}

const shipmentKeys = Object.keys(shipmentSchema.shape) as (keyof ShipmentFormInput)[]

export function ReviewForm({ doc, onFocusField }: { doc: CargoDocument; onFocusField: (f: ExtractedField | null) => void }) {
  const navigate = useNavigate()
  const { confirm } = useDocumentAction(doc.id)
  const [docType, setDocType] = useState<DocumentType>(doc.doc_type)
  const [mode, setMode] = useState<'create' | 'attach'>('create')
  const [shipmentId, setShipmentId] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const byTarget = Object.fromEntries(
    doc.extracted_fields.filter((f) => FIELD_MAP[f.name]).map((f) => [FIELD_MAP[f.name], f]),
  ) as Partial<Record<keyof ShipmentFormInput, ExtractedField>>
  const { register, control, handleSubmit, setError, formState } = useForm<ShipmentFormInput, unknown, ShipmentFormOutput>({
    resolver: zodResolver(shipmentSchema),
    defaultValues: initialValues(doc),
  })
  const errors = formState.errors

  const ocrField = (name: keyof ShipmentFormInput, label: string, type = 'text') => (
    <div onFocus={() => onFocusField(byTarget[name] ?? null)}>
      <TextField label={label} type={type} {...register(name)} error={errors[name]?.message as string | undefined} />
      {byTarget[name] && (
        <p className="mt-0.5 text-xs text-muted">
          из документа <Confidence value={byTarget[name]?.confidence} />
        </p>
      )}
    </div>
  )

  const submitCreate = handleSubmit(async (values) => {
    setFormError(null)
    const shipment = { ...values, customer: Number(values.customer), pieces: Number(values.pieces), planned_delivery_date: values.planned_delivery_date || null }
    try {
      const result = await confirm.mutateAsync({ doc_type: docType, action: 'create', shipment })
      if (result.shipment) navigate(`/shipments/${result.shipment.id}`)
    } catch (error) {
      const nested = error instanceof ApiError ? (error.details.shipment as Record<string, unknown> | undefined) : undefined
      setFormError(
        nested ? applyApiErrors(new ApiError(error instanceof Error ? error.message : '', 400, 'validation_error', nested), shipmentKeys, setError) : applyApiErrors(error, [], setError),
      )
    }
  })

  const submitAttach = async () => {
    setFormError(null)
    try {
      await confirm.mutateAsync({ doc_type: docType, action: 'attach', shipment_id: Number(shipmentId) })
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Ошибка')
    }
  }

  return (
    <div className="space-y-4">
      <FormAlert message={formError} />
      <SelectField label="Тип документа" value={docType} onChange={(e) => setDocType(e.target.value as DocumentType)}>
        {(Object.keys(documentTypeLabels) as DocumentType[]).map((t) => (
          <option key={t} value={t}>
            {documentTypeLabels[t]}
          </option>
        ))}
      </SelectField>
      <div role="radiogroup" aria-label="Что сделать" className="flex gap-4 text-sm">
        <label className="flex items-center gap-2">
          <input type="radio" checked={mode === 'create'} onChange={() => setMode('create')} /> Создать новый груз
        </label>
        <label className="flex items-center gap-2">
          <input type="radio" checked={mode === 'attach'} onChange={() => setMode('attach')} /> Привязать к существующему
        </label>
      </div>

      {mode === 'attach' ? (
        <div className="space-y-3">
          <TextField label="ID груза" inputMode="numeric" value={shipmentId} onChange={(e) => setShipmentId(e.target.value)} />
          <Button loading={confirm.isPending} disabled={!/^\d+$/.test(shipmentId)} onClick={() => void submitAttach()}>
            Подтвердить и привязать
          </Button>
        </div>
      ) : (
        <form onSubmit={submitCreate} noValidate className="space-y-3">
          <Controller
            control={control}
            name="customer"
            render={({ field }) => <CustomerPicker value={field.value} onChange={field.onChange} error={errors.customer?.message} />}
          />
          <TextField label="Описание груза" {...register('description')} error={errors.description?.message} />
          <div className="grid gap-3 sm:grid-cols-2">
            {ocrField('sender_name', 'Отправитель')}
            {ocrField('recipient_name', 'Получатель')}
            {ocrField('recipient_phone', 'Телефон получателя', 'tel')}
            {ocrField('weight_kg', 'Вес, кг')}
            {ocrField('pieces', 'Мест')}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <SelectField label="Страна отправления" {...register('origin_country')}>
              {countryOptions}
            </SelectField>
            <TextField label="Город отправления" {...register('origin_city')} error={errors.origin_city?.message} />
            <SelectField label="Страна назначения" {...register('destination_country')}>
              {countryOptions}
            </SelectField>
            <TextField label="Город назначения" {...register('destination_city')} error={errors.destination_city?.message} />
          </div>
          <Button type="submit" loading={confirm.isPending}>
            Подтвердить и создать груз
          </Button>
        </form>
      )}
    </div>
  )
}

const countryOptions = (Object.keys(countryLabels) as RouteCountry[]).map((c) => (
  <option key={c} value={c}>
    {countryLabels[c]}
  </option>
))
