import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useLocation, useNavigate } from 'react-router'

import { Button } from '@/components/ui/Button'
import { TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { authApi } from '@/features/auth/api'
import { useAuth } from '@/features/auth/AuthContext'
import { type LoginValues, loginSchema } from '@/features/auth/schemas'
import { AuthLayout } from '@/layouts/AuthLayout'
import { applyApiErrors } from '@/utils/formErrors'

export function LoginPage() {
  const { startSession } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [formError, setFormError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({ resolver: zodResolver(loginSchema) })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      startSession(await authApi.login(values.email, values.password))
      const from = (location.state as { from?: string } | null)?.from
      navigate(from && from !== '/login' ? from : '/', { replace: true })
    } catch (error) {
      setFormError(applyApiErrors(error, ['email', 'password'], setError))
    }
  })

  return (
    <AuthLayout title="Вход" subtitle="Войдите в панель вашей компании">
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <FormAlert message={formError} />
        <TextField label="Email" type="email" autoComplete="email" {...register('email')} error={errors.email?.message} />
        <TextField
          label="Пароль"
          type="password"
          autoComplete="current-password"
          {...register('password')}
          error={errors.password?.message}
        />
        <div className="flex justify-end">
          <Link to="/forgot-password" className="text-sm text-primary hover:text-primary-hover">
            Забыли пароль?
          </Link>
        </div>
        <Button type="submit" loading={isSubmitting} className="w-full">
          Войти
        </Button>
        <p className="text-center text-sm text-muted">
          Нет аккаунта?{' '}
          <Link to="/register" className="font-medium text-primary hover:text-primary-hover">
            Зарегистрировать компанию
          </Link>
        </p>
      </form>
    </AuthLayout>
  )
}
