import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useSearchParams } from 'react-router'

import { Button } from '@/components/ui/Button'
import { TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { authApi } from '@/features/auth/api'
import { type ResetValues, resetSchema } from '@/features/auth/schemas'
import { AuthLayout } from '@/layouts/AuthLayout'
import { applyApiErrors } from '@/utils/formErrors'

export function ResetPasswordPage() {
  const [params] = useSearchParams()
  const uid = params.get('uid') ?? ''
  const token = params.get('token') ?? ''
  const [done, setDone] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<ResetValues>({ resolver: zodResolver(resetSchema) })

  const onSubmit = handleSubmit(async ({ new_password }) => {
    setFormError(null)
    try {
      await authApi.resetPassword(uid, token, new_password)
      setDone(true)
    } catch (error) {
      setFormError(applyApiErrors(error, ['new_password'], setError))
    }
  })

  if (!uid || !token) {
    return (
      <AuthLayout title="Сброс пароля">
        <FormAlert message="Ссылка неполная. Запросите сброс пароля ещё раз." />
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Новый пароль">
      {done ? (
        <div className="space-y-4">
          <FormAlert tone="success" message="Пароль изменён. Все другие сеансы завершены." />
          <Link to="/login" className="block text-center text-sm font-medium text-primary hover:text-primary-hover">
            Войти
          </Link>
        </div>
      ) : (
        <form onSubmit={onSubmit} noValidate className="space-y-4">
          <FormAlert message={formError} />
          <TextField
            label="Новый пароль"
            type="password"
            autoComplete="new-password"
            {...register('new_password')}
            error={errors.new_password?.message}
          />
          <TextField
            label="Повторите пароль"
            type="password"
            autoComplete="new-password"
            {...register('confirm')}
            error={errors.confirm?.message}
          />
          <Button type="submit" loading={isSubmitting} className="w-full">
            Сохранить пароль
          </Button>
        </form>
      )}
    </AuthLayout>
  )
}
