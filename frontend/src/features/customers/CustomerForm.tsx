import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { Button } from '@/components/ui/Button'
import { SelectField, TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import type { Customer } from '@/types/customers'
import { applyApiErrors } from '@/utils/formErrors'

import { useSaveCustomer } from './api'

const schema = z.object({
  name: z.string().trim().min(2, 'Введите имя').max(200),
  company_name: z.string().trim().max(200),
  phone: z.string().trim().regex(/^[+\d\s()-]{7,}$/, 'Введите телефон, например +996 555 123 456'),
  email: z.union([z.literal(''), z.email('Некорректный email')]),
  country: z.enum(['', 'KG', 'KZ', 'UZ']),
  city: z.string().trim().max(100),
  address: z.string().trim().max(300),
  notes: z.string().max(2000),
})
type Values = z.infer<typeof schema>
const fields = Object.keys(schema.shape) as (keyof Values)[]

export function CustomerForm({ customer, onSaved }: { customer?: Customer; onSaved: (c: Customer) => void }) {
  const save = useSaveCustomer()
  const [formError, setFormError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: customer?.name ?? '',
      company_name: customer?.company_name ?? '',
      phone: customer?.phone ?? '',
      email: customer?.email ?? '',
      country: customer?.country ?? 'KG',
      city: customer?.city ?? '',
      address: customer?.address ?? '',
      notes: customer?.notes ?? '',
    },
  })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      onSaved(await save.mutateAsync({ id: customer?.id, ...values }))
    } catch (error) {
      setFormError(applyApiErrors(error, fields, setError))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-3">
      <FormAlert message={formError} />
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField label="Имя / контактное лицо" {...register('name')} error={errors.name?.message} />
        <TextField label="Компания" {...register('company_name')} error={errors.company_name?.message} />
        <TextField label="Телефон" type="tel" {...register('phone')} error={errors.phone?.message} />
        <TextField label="Email" type="email" {...register('email')} error={errors.email?.message} />
        <SelectField label="Страна" {...register('country')} error={errors.country?.message}>
          <option value="">—</option>
          <option value="KG">Кыргызстан</option>
          <option value="KZ">Казахстан</option>
          <option value="UZ">Узбекистан</option>
        </SelectField>
        <TextField label="Город" {...register('city')} error={errors.city?.message} />
      </div>
      <TextField label="Адрес" {...register('address')} error={errors.address?.message} />
      <TextField label="Заметки" {...register('notes')} error={errors.notes?.message} />
      <div className="flex justify-end">
        <Button type="submit" loading={isSubmitting}>
          {customer ? 'Сохранить' : 'Добавить клиента'}
        </Button>
      </div>
    </form>
  )
}
