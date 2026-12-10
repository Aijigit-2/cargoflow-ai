import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import { Spinner } from '@/components/ui/Spinner'
import type { Role } from '@/types/auth'

import { useAuth } from './AuthContext'

export function RequireAuth({ children }: { children: ReactNode }) {
  const { status, membership } = useAuth()
  const location = useLocation()

  if (status === 'loading') {
    return (
      <div className="flex h-full items-center justify-center">
        <Spinner />
      </div>
    )
  }
  if (status === 'anonymous') {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  if (!membership) {
    return (
      <div className="mx-auto max-w-md py-24 text-center">
        <h1 className="text-xl font-semibold">Нет доступа к панели компании</h1>
        <p className="mt-2 text-sm text-muted">
          Ваш аккаунт не является сотрудником ни одной компании. Клиентский кабинет появится в следующей версии.
        </p>
      </div>
    )
  }
  return children
}

/** Renders children only for the given roles; otherwise a clear "no access" message (backend checks too). */
export function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { membership } = useAuth()
  if (!membership || !roles.includes(membership.role)) {
    return (
      <div className="mx-auto max-w-md py-24 text-center">
        <h1 className="text-xl font-semibold">Недостаточно прав</h1>
        <p className="mt-2 text-sm text-muted">Этот раздел доступен другим ролям. Обратитесь к владельцу компании.</p>
      </div>
    )
  }
  return children
}

export function GuestOnly({ children }: { children: ReactNode }) {
  const { status } = useAuth()
  if (status === 'loading') return null
  if (status === 'authenticated') return <Navigate to="/" replace />
  return children
}
