import type { ReactNode } from 'react'
import { Outlet, type RouteObject } from 'react-router'

import { GuestOnly, RequireAuth, RequireRole } from '@/features/auth/RequireAuth'
import { AppLayout } from '@/layouts/AppLayout'
import { AcceptInvitationPage } from '@/pages/auth/AcceptInvitationPage'
import { ForgotPasswordPage } from '@/pages/auth/ForgotPasswordPage'
import { LoginPage } from '@/pages/auth/LoginPage'
import { RegisterPage } from '@/pages/auth/RegisterPage'
import { ResetPasswordPage } from '@/pages/auth/ResetPasswordPage'
import { HomePage } from '@/pages/HomePage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { SystemStatusPage } from '@/pages/SystemStatusPage'
import { TeamPage } from '@/pages/TeamPage'

const guest = (element: ReactNode) => <GuestOnly>{element}</GuestOnly>

export const routes: RouteObject[] = [
  { path: '/login', element: guest(<LoginPage />) },
  { path: '/register', element: guest(<RegisterPage />) },
  { path: '/forgot-password', element: guest(<ForgotPasswordPage />) },
  { path: '/reset-password', element: <ResetPasswordPage /> },
  { path: '/invite/:token', element: <AcceptInvitationPage /> },
  {
    element: (
      <RequireAuth>
        <AppLayout />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <HomePage /> },
      {
        path: 'team',
        element: (
          <RequireRole roles={['OWNER', 'MANAGER']}>
            <Outlet />
          </RequireRole>
        ),
        children: [{ index: true, element: <TeamPage /> }],
      },
      { path: 'system', element: <SystemStatusPage /> },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
]
