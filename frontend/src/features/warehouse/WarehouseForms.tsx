import { zodResolver } from '@hookform/resolvers/zod'
import { type FormEvent, useState } from 'react'
import { useForm } from 'react-hook-form'

import { Button } from '@/components/ui/Button'
import { TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { applyApiErrors } from '@/utils/formErrors'

import { useMeasure, useMove, useReceive, useReportDamage, useUploadPhoto } from './api'
import { LocationSelect } from './LocationSelect'
import { MeasurementFields } from './MeasurementFields'
import { compactMeasurement, emptyMeasurement, type MeasurementInput, type MeasurementOutput, measurementSchema } from './schema'

interface FormProps {
  shipmentId: number
  onDone: () => void
}

const measurementKeys = ['weight_kg', 'length_cm', 'width_cm', 'height_cm', 'comment'] as const

function Actions({ loading, label, onCancel }: { loading: boolean; label: string; onCancel: () => void }) {
  return (
    <div className="flex justify-end gap-2 pt-2">
      <Button variant="ghost" onClick={onCancel}>
        Отмена
      </Button>
      <Button type="submit" loading={loading}>
        {label}
      </Button>
    </div>
  )
}

export function ReceiveForm({ shipmentId, onDone, hasPackages }: FormProps & { hasPackages: boolean }) {
  const receive = useReceive(shipmentId)
  const [location, setLocation] = useState('')
  const [damaged, setDamaged] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const form = useForm<MeasurementInput, unknown, MeasurementOutput>({
    resolver: zodResolver(measurementSchema),
    defaultValues: emptyMeasurement,
  })

  const onSubmit = form.handleSubmit(async (values) => {
    setFormError(null)
    try {
      await receive.mutateAsync({ ...compactMeasurement(values), location: location ? Number(location) : null, is_damaged: damaged })
      onDone()
    } catch (error) {
      setFormError(applyApiErrors(error, [...measurementKeys], form.setError))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-3">
      <FormAlert message={formError} />
      <LocationSelect value={location} onChange={(e) => setLocation(e.target.value)} />
      {hasPackages ? (
        <p className="text-sm text-muted">Вес и размеры задаются местами груза.</p>
      ) : (
        <>
          <p className="text-sm text-muted">Фактический замер (необязательно, заменит данные заявки):</p>
          <MeasurementFields register={form.register} errors={form.formState.errors} />
        </>
      )}
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={damaged} onChange={(e) => setDamaged(e.target.checked)} />
        Есть повреждения
      </label>
      <TextField
        label={damaged ? 'Описание повреждения' : 'Комментарий'}
        {...form.register('comment')}
        error={form.formState.errors.comment?.message}
      />
      <Actions loading={receive.isPending} label="Принять на склад" onCancel={onDone} />
    </form>
  )
}

export function MeasureForm({ shipmentId, onDone }: FormProps) {
  const measure = useMeasure(shipmentId)
  const [formError, setFormError] = useState<string | null>(null)
  const form = useForm<MeasurementInput, unknown, MeasurementOutput>({
    resolver: zodResolver(measurementSchema),
    defaultValues: emptyMeasurement,
  })
  const onSubmit = form.handleSubmit(async (values) => {
    setFormError(null)
    try {
      await measure.mutateAsync(compactMeasurement(values))
      onDone()
    } catch (error) {
      setFormError(applyApiErrors(error, [...measurementKeys], form.setError))
    }
  })
  return (
    <form onSubmit={onSubmit} noValidate className="space-y-3">
      <FormAlert message={formError} />
      <MeasurementFields register={form.register} errors={form.formState.errors} />
      <TextField label="Комментарий" {...form.register('comment')} />
      <Actions loading={measure.isPending} label="Сохранить замер" onCancel={onDone} />
    </form>
  )
}

export function MoveForm({ shipmentId, onDone }: FormProps) {
  const move = useMove(shipmentId)
  const [location, setLocation] = useState('')
  const [error, setError] = useState<string | null>(null)
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (!location) return setError('Выберите ячейку.')
    try {
      await move.mutateAsync({ location: Number(location) })
      onDone()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Ошибка')
    }
  }
  return (
    <form onSubmit={(e) => void submit(e)} className="space-y-3">
      <FormAlert message={error} />
      <LocationSelect label="Новая ячейка" emptyLabel="Выберите ячейку" value={location} onChange={(e) => setLocation(e.target.value)} />
      <Actions loading={move.isPending} label="Переместить" onCancel={onDone} />
    </form>
  )
}

export function DamageForm({ shipmentId, onDone }: FormProps) {
  const damage = useReportDamage(shipmentId)
  const [comment, setComment] = useState('')
  const [error, setError] = useState<string | null>(null)
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (!comment.trim()) return setError('Опишите повреждение.')
    try {
      await damage.mutateAsync({ comment })
      onDone()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Ошибка')
    }
  }
  return (
    <form onSubmit={(e) => void submit(e)} className="space-y-3">
      <FormAlert message={error} />
      <TextField label="Что повреждено" value={comment} onChange={(e) => setComment(e.target.value)} maxLength={500} />
      <p className="text-xs text-muted">Совет: сразу добавьте фото повреждения.</p>
      <Actions loading={damage.isPending} label="Зафиксировать" onCancel={onDone} />
    </form>
  )
}

const MAX_PHOTO_MB = 10

export function PhotoForm({ shipmentId, onDone }: FormProps) {
  const upload = useUploadPhoto(shipmentId)
  const [file, setFile] = useState<File | null>(null)
  const [caption, setCaption] = useState('')
  const [error, setError] = useState<string | null>(null)
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (!file) return setError('Выберите фото.')
    if (file.size > MAX_PHOTO_MB * 1024 * 1024) return setError(`Файл больше ${MAX_PHOTO_MB} МБ.`)
    try {
      await upload.mutateAsync({ file, caption })
      onDone()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Ошибка')
    }
  }
  return (
    <form onSubmit={(e) => void submit(e)} className="space-y-3">
      <FormAlert message={error} />
      <div>
        <label htmlFor="photo-file" className="mb-1 block text-sm font-medium">
          Фото (JPG, PNG, WEBP до {MAX_PHOTO_MB} МБ)
        </label>
        <input
          id="photo-file"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          capture="environment"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="block w-full text-sm"
        />
      </div>
      <TextField label="Подпись" value={caption} onChange={(e) => setCaption(e.target.value)} maxLength={200} />
      <Actions loading={upload.isPending} label="Загрузить" onCancel={onDone} />
    </form>
  )
}
