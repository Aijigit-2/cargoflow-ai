import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router'
import { z } from 'zod'

import { Button } from '@/components/ui/Button'
import { TextField } from '@/components/ui/Field'
import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { authApi } from '@/features/auth/api'
import { useAuth } from '@/features/auth/AuthContext'
import { passwordSchema } from '@/features/auth/schemas'
import { AuthLayout } from '@/layouts/AuthLayout'
import { roleLabels } from '@/types/auth'
import { applyApiErrors } from '@/utils/formErrors'

const newUserSchema = z.object({ full_name: z.string().trim().min(2, 'Введите имя'), password: passwordSchema })
type NewUserValues = z.infer<typeof newUserSchema>

export function AcceptInvitationPage() {
  const { token = '' } = useParams()
  const navigate = useNavigate()
  const { status, user, startSession } = useAuth()
  const [formError, setFormError] = useState<string | null>(null)
  const invitation = useQuery({ queryKey: ['invitation', token], queryFn: () => authApi.invitation(token), retry: false })

  const form = useForm<NewUserValues>({ resolver: zodResolver(newUserSchema) })
  const acceptExisting = useMutation({
    mutationFn: () => authApi.acceptInvitation(token, {}),
    onSuccess: (response) => {
      startSession(response)
      navigate('/', { replace: true })
    },
    onError: (error) => setFormError(applyApiErrors(error, [], form.setError)),
  })

  const onSubmitNew = form.handleSubmit(async (values) => {
    setFormError(null)
    try {
      startSession(await authApi.acceptInvitation(token, values))
      navigate('/', { replace: true })
    } catch (error) {
      setFormError(applyApiErrors(error, ['full_name', 'password'], form.setError))
    }
  })

  if (invitation.isPending) {
    return (
      <AuthLayout title="Приглашение">
        <Spinner />
      </AuthLayout>
    )
  }
  if (invitation.isError) {
    return (
      <AuthLayout title="Приглашение">
        <FormAlert message="Приглашение не найдено, отозвано или устарело. Попросите владельца отправить новое." />
      </AuthLayout>
    )
  }

  const info = invitation.data
  const subtitle = `${info.organization_name} приглашает вас на роль «${roleLabels[info.role]}»`

  if (info.user_exists) {
    const loggedInAsInvitee = status === 'authenticated' && user?.email.toLowerCase() === info.email.toLowerCase()
    return (
      <AuthLayout title="Приглашение в команду" subtitle={subtitle}>
        <div className="space-y-4">
          <FormAlert message={formError} />
          {loggedInAsInvitee ? (
            <Button className="w-full" loading={acceptExisting.isPending} onClick={() => acceptExisting.mutate()}>
              Принять приглашение
            </Button>
          ) : (
            <>
              <p className="text-sm text-muted">
                Аккаунт {info.email} уже существует. Войдите в него и снова откройте эту ссылку.
              </p>
              <Link
                to="/login"
                state={{ from: `/invite/${token}` }}
                className="block text-center text-sm font-medium text-primary hover:text-primary-hover"
              >
                Войти как {info.email}
              </Link>
            </>
          )}
        </div>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Приглашение в команду" subtitle={subtitle}>
      <form onSubmit={onSubmitNew} noValidate className="space-y-4">
        <FormAlert message={formError} />
        <TextField label="Email" value={info.email} disabled readOnly />
        <TextField label="Ваше имя" {...form.register('full_name')} error={form.formState.errors.full_name?.message} />
        <TextField
          label="Пароль"
          type="password"
          autoComplete="new-password"
          {...form.register('password')}
          error={form.formState.errors.password?.message}
        />
        <Button type="submit" loading={form.formState.isSubmitting} className="w-full">
          Присоединиться
        </Button>
      </form>
    </AuthLayout>
  )
}
