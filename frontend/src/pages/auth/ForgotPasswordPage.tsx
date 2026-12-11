import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'

import { Button } from '@/components/ui/Button'
import { TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { authApi } from '@/features/auth/api'
import { type ForgotValues, forgotSchema } from '@/features/auth/schemas'
import { AuthLayout } from '@/layouts/AuthLayout'
import { applyApiErrors } from '@/utils/formErrors'

export function ForgotPasswordPage() {
  const [sent, setSent] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<ForgotValues>({ resolver: zodResolver(forgotSchema) })

  const onSubmit = handleSubmit(async ({ email }) => {
    setFormError(null)
    try {
      await authApi.forgotPassword(email)
      setSent(true)
    } catch (error) {
      setFormError(applyApiErrors(error, ['email'], setError))
    }
  })

  return (
    <AuthLayout title="Восстановление пароля" subtitle="Отправим ссылку для сброса на ваш email">
      {sent ? (
        <FormAlert tone="success" message="Если такой аккаунт существует, мы отправили письмо со ссылкой." />
      ) : (
        <form onSubmit={onSubmit} noValidate className="space-y-4">
          <FormAlert message={formError} />
          <TextField label="Email" type="email" {...register('email')} error={errors.email?.message} />
          <Button type="submit" loading={isSubmitting} className="w-full">
            Отправить ссылку
          </Button>
        </form>
      )}
      <p className="mt-4 text-center text-sm">
        <Link to="/login" className="text-primary hover:text-primary-hover">
          Вернуться ко входу
        </Link>
      </p>
    </AuthLayout>
  )
}
