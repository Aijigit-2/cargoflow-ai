import { useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react'

import { refreshAccessToken, setSessionExpiredHandler } from '@/services/api'
import type { MembershipBrief, SessionResponse, User } from '@/types/auth'

import { authApi } from './api'
import { type AuthContextValue, type AuthStatus, AuthContext } from './AuthContext'
import { session } from './session'

function pickMembership(user: User, preferredSlug: string | null): MembershipBrief | null {
  const staff = user.memberships.filter((m) => m.role !== 'CLIENT')
  return staff.find((m) => m.organization_slug === preferredSlug) ?? staff[0] ?? null
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [user, setUser] = useState<User | null>(null)
  const [organizationSlug, setOrganizationSlug] = useState<string | null>(session.getOrganization())

  const applyUser = useCallback((next: User) => {
    const membership = pickMembership(next, session.getOrganization())
    session.setOrganization(membership?.organization_slug ?? null)
    setOrganizationSlug(membership?.organization_slug ?? null)
    setUser(next)
    setStatus('authenticated')
  }, [])

  const clear = useCallback(() => {
    session.setAccessToken(null)
    setUser(null)
    setStatus('anonymous')
    queryClient.clear()
  }, [queryClient])

  // Restore the session from the refresh cookie on page load.
  useEffect(() => {
    let cancelled = false
    refreshAccessToken()
      .then((token) => (token ? authApi.me() : null))
      .then((me) => {
        if (cancelled) return
        if (me) applyUser(me)
        else setStatus('anonymous')
      })
      .catch(() => !cancelled && setStatus('anonymous'))
    return () => {
      cancelled = true
    }
  }, [applyUser])

  useEffect(() => setSessionExpiredHandler(clear), [clear])

  const startSession = useCallback(
    (response: SessionResponse) => {
      session.setAccessToken(response.access)
      queryClient.clear()
      applyUser(response.user)
    },
    [applyUser, queryClient],
  )

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } finally {
      clear()
    }
  }, [clear])

  const switchOrganization = useCallback(
    (slug: string) => {
      session.setOrganization(slug)
      setOrganizationSlug(slug)
      queryClient.clear()
    },
    [queryClient],
  )

  const value = useMemo<AuthContextValue>(() => {
    const membership =
      user?.memberships.find((m) => m.organization_slug === organizationSlug && m.role !== 'CLIENT') ?? null
    const clientMembership = user?.memberships.find((m) => m.role === 'CLIENT') ?? null
    return { status, user, membership, clientMembership, startSession, logout, switchOrganization }
  }, [status, user, organizationSlug, startSession, logout, switchOrganization])

  return <AuthContext value={value}>{children}</AuthContext>
}
