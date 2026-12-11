import { createContext, useContext } from 'react'

import type { MembershipBrief, SessionResponse, User } from '@/types/auth'

export type AuthStatus = 'loading' | 'authenticated' | 'anonymous'

export interface AuthContextValue {
  status: AuthStatus
  user: User | null
  /** Current staff membership (internal panel). */
  membership: MembershipBrief | null
  /** Client-portal access, if the user is a client of some company. */
  clientMembership: MembershipBrief | null
  startSession: (response: SessionResponse) => void
  logout: () => Promise<void>
  switchOrganization: (slug: string) => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>')
  return value
}
