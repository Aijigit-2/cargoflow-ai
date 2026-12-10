import { api, toApiError } from '@/services/api'
import type { SessionResponse, StaffRole, User } from '@/types/auth'

async function call<T>(request: Promise<{ data: T }>): Promise<T> {
  try {
    return (await request).data
  } catch (error) {
    throw toApiError(error)
  }
}

export interface RegisterInput {
  organization_name: string
  country: 'KG' | 'KZ' | 'UZ'
  full_name: string
  email: string
  password: string
}

export interface InvitationInfo {
  email: string
  role: StaffRole
  organization_name: string
  expires_at: string
  user_exists: boolean
}

export const authApi = {
  login: (email: string, password: string) => call(api.post<SessionResponse>('/auth/login/', { email, password })),
  register: (input: RegisterInput) => call(api.post<SessionResponse>('/auth/register/', input)),
  refresh: () => call(api.post<SessionResponse>('/auth/refresh/')),
  logout: () => call(api.post<void>('/auth/logout/')),
  me: () => call(api.get<User>('/auth/me/')),
  forgotPassword: (email: string) => call(api.post<void>('/auth/password/forgot/', { email })),
  resetPassword: (uid: string, token: string, new_password: string) =>
    call(api.post<void>('/auth/password/reset/', { uid, token, new_password })),
  invitation: (token: string) => call(api.get<InvitationInfo>(`/auth/invitations/${token}/`)),
  acceptInvitation: (token: string, body: { full_name?: string; password?: string }) =>
    call(api.post<SessionResponse>(`/auth/invitations/${token}/`, body)),
}
