import { zodResolver } from '@hookform/resolvers/zod'
import { Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { Button } from '@/components/ui/Button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { ErrorState } from '@/components/ui/ErrorState'
import { TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import type { Package } from '@/types/shipments'
import { formatNumber } from '@/utils/format'
import { applyApiErrors } from '@/utils/formErrors'

import { useAddPackage, useDeletePackage, usePackages } from './api'

const num = z
  .string()
  .trim()
  .refine((v) => v === '' || (/^\d+([.,]\d+)?$/.test(v) && Number(v.replace(',', '.')) > 0), 'Число больше 0')
  .transform((v) => (v === '' ? null : v.replace(',', '.')))
const schema = z.object({
  description: z.string().max(200),
  weight_kg: z.string().regex(/^\d+([.,]\d+)?$/, 'Укажите вес').transform((v) => v.replace(',', '.')),
  length_cm: num,
  width_cm: num,
  height_cm: num,
})

export function PackagesCard({ shipmentId, canEdit }: { shipmentId: number; canEdit: boolean }) {
  const packages = usePackages(shipmentId)
  const add = useAddPackage(shipmentId)
  const remove = useDeletePackage(shipmentId)
  const [toDelete, setToDelete] = useState<Package | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<z.input<typeof schema>, unknown, z.output<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { description: '', weight_kg: '', length_cm: '', width_cm: '', height_cm: '' },
  })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      await add.mutateAsync(values)
      reset()
    } catch (error) {
      setFormError(applyApiErrors(error, ['weight_kg', 'length_cm', 'width_cm', 'height_cm', 'description'], setError))
    }
  })

  if (packages.isPending) return <Spinner />
  if (packages.isError) return <ErrorState message={packages.error.message} onRetry={() => void packages.refetch()} />

  return (
    <div className="space-y-4">
      {packages.data.length === 0 ? (
        <p className="text-sm text-muted">Места не детализированы. Добавьте места, чтобы вес и объём считались по ним.</p>
      ) : (
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border text-muted">
            <tr>
              <th className="py-2 pr-3 font-medium">Метка</th>
              <th className="py-2 pr-3 font-medium">Описание</th>
              <th className="py-2 pr-3 text-right font-medium">Вес, кг</th>
              <th className="py-2 pr-3 text-right font-medium">Объём, м³</th>
              {canEdit && <th aria-label="Действия" />}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {packages.data.map((p) => (
              <tr key={p.id}>
                <td className="py-2 pr-3 font-mono">{p.label}</td>
                <td className="py-2 pr-3">{p.description || '—'}</td>
                <td className="py-2 pr-3 text-right">{formatNumber(p.weight_kg)}</td>
                <td className="py-2 pr-3 text-right">{formatNumber(p.volume_m3)}</td>
                {canEdit && (
                  <td className="py-2 text-right">
                    <button type="button" aria-label={`Удалить место ${p.label}`} onClick={() => setToDelete(p)} className="p-1 text-muted hover:text-danger">
                      <Trash2 className="size-4" aria-hidden />
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {canEdit && (
        <form onSubmit={onSubmit} noValidate className="space-y-2 border-t border-border pt-4">
          <FormAlert message={formError ?? (remove.isError ? remove.error.message : null)} />
          <div className="grid gap-2 sm:grid-cols-[2fr_1fr_1fr_1fr_1fr_auto] sm:items-start">
            <TextField label="Описание места" {...register('description')} />
            <TextField label="Вес, кг" inputMode="decimal" {...register('weight_kg')} error={errors.weight_kg?.message} />
            <TextField label="Д, см" inputMode="decimal" {...register('length_cm')} error={errors.length_cm?.message} />
            <TextField label="Ш, см" inputMode="decimal" {...register('width_cm')} error={errors.width_cm?.message} />
            <TextField label="В, см" inputMode="decimal" {...register('height_cm')} error={errors.height_cm?.message} />
            <Button type="submit" loading={add.isPending} className="sm:mt-6">
              Добавить место
            </Button>
          </div>
        </form>
      )}

      <ConfirmDialog
        open={toDelete !== null}
        title="Удалить место?"
        description={`Место ${toDelete?.label ?? ''} будет удалено, итоги груза пересчитаются.`}
        confirmLabel="Удалить"
        loading={remove.isPending}
        onCancel={() => setToDelete(null)}
        onConfirm={() => toDelete && remove.mutate(toDelete.id, { onSettled: () => setToDelete(null) })}
      />
    </div>
  )
}
