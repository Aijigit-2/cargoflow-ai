import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router'

import { Button } from '@/components/ui/Button'
import { SelectField, TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { authApi } from '@/features/auth/api'
import { useAuth } from '@/features/auth/AuthContext'
import { type RegisterValues, registerSchema } from '@/features/auth/schemas'
import { AuthLayout } from '@/layouts/AuthLayout'
import { applyApiErrors } from '@/utils/formErrors'

export function RegisterPage() {
  const { startSession } = useAuth()
  const navigate = useNavigate()
  const [formError, setFormError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({ resolver: zodResolver(registerSchema), defaultValues: { country: 'KG' } })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      startSession(await authApi.register(values))
      navigate('/', { replace: true })
    } catch (error) {
      setFormError(applyApiErrors(error, ['organization_name', 'country', 'full_name', 'email', 'password'], setError))
    }
  })

  return (
    <AuthLayout title="Регистрация компании" subtitle="Вы станете владельцем аккаунта компании">
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <FormAlert message={formError} />
        <TextField label="Название компании" {...register('organization_name')} error={errors.organization_name?.message} />
        <SelectField label="Страна" {...register('country')} error={errors.country?.message}>
          <option value="KG">Кыргызстан</option>
          <option value="KZ">Казахстан</option>
          <option value="UZ">Узбекистан</option>
        </SelectField>
        <TextField label="Ваше имя" autoComplete="name" {...register('full_name')} error={errors.full_name?.message} />
        <TextField label="Email" type="email" autoComplete="email" {...register('email')} error={errors.email?.message} />
        <TextField
          label="Пароль"
          type="password"
          autoComplete="new-password"
          {...register('password')}
          error={errors.password?.message}
        />
        <Button type="submit" loading={isSubmitting} className="w-full">
          Создать аккаунт
        </Button>
        <p className="text-center text-sm text-muted">
          Уже есть аккаунт?{' '}
          <Link to="/login" className="font-medium text-primary hover:text-primary-hover">
            Войти
          </Link>
        </p>
      </form>
    </AuthLayout>
  )
}
