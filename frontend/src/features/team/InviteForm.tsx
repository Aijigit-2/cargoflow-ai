import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { Button } from '@/components/ui/Button'
import { SelectField, TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { roleLabels, staffRoles } from '@/types/auth'
import { applyApiErrors } from '@/utils/formErrors'

import { useCreateInvitation } from './api'

const schema = z.object({
  email: z.email('Введите корректный email'),
  role: z.enum(['OWNER', 'MANAGER', 'WAREHOUSE', 'DISPATCHER']),
})
type Values = z.infer<typeof schema>

export function InviteForm() {
  const create = useCreateInvitation()
  const [message, setMessage] = useState<{ tone: 'error' | 'success'; text: string } | null>(null)
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { role: 'MANAGER' } })

  const onSubmit = handleSubmit(async (values) => {
    setMessage(null)
    try {
      await create.mutateAsync(values)
      reset({ email: '', role: values.role })
      setMessage({ tone: 'success', text: `Приглашение отправлено на ${values.email}.` })
    } catch (error) {
      const general = applyApiErrors(error, ['email', 'role'], setError)
      if (general) setMessage({ tone: 'error', text: general })
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-[1fr_180px_auto] sm:items-start">
        <TextField label="Email сотрудника" type="email" {...register('email')} error={errors.email?.message} />
        <SelectField label="Роль" {...register('role')} error={errors.role?.message}>
          {staffRoles.map((role) => (
            <option key={role} value={role}>
              {roleLabels[role]}
            </option>
          ))}
        </SelectField>
        <Button type="submit" loading={create.isPending} className="sm:mt-6">
          Пригласить
        </Button>
      </div>
      {message && <FormAlert tone={message.tone} message={message.text} />}
    </form>
  )
}
