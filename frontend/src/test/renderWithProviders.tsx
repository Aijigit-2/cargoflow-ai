import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'

import { routes } from '@/app/routes'
import { authApi } from '@/features/auth/api'
import { AuthProvider } from '@/features/auth/AuthProvider'
import * as apiModule from '@/services/api'
import type { Role, User } from '@/types/auth'

export function makeUser(role: Role = 'OWNER', overrides: Partial<User> = {}): User {
  return {
    id: 1,
    email: 'owner@example.com',
    full_name: 'Айбек',
    phone: '',
    memberships: [{ organization_id: 1, organization_name: 'Silk Road Cargo', organization_slug: 'silk-road', role }],
    ...overrides,
  }
}

/** Render the real route tree. `user` = logged-in session restored from the refresh cookie; null = anonymous. */
export function renderRoute(path = '/', user: User | null = null) {
  vi.spyOn(apiModule, 'refreshAccessToken').mockResolvedValue(user ? 'access-token' : null)
  if (user) vi.spyOn(authApi, 'me').mockResolvedValue(user)

  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  const utils = render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>,
  )
  return { ...utils, router }
}
