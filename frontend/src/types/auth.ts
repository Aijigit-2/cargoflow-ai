export type Role = 'OWNER' | 'MANAGER' | 'WAREHOUSE' | 'DISPATCHER' | 'CLIENT'
export type StaffRole = Exclude<Role, 'CLIENT'>

export interface MembershipBrief {
  organization_id: number
  organization_name: string
  organization_slug: string
  role: Role
}

export interface User {
  id: number
  email: string
  full_name: string
  phone: string
  memberships: MembershipBrief[]
}

export interface SessionResponse {
  access: string
  user: User
}

export const roleLabels: Record<Role, string> = {
  OWNER: 'Владелец',
  MANAGER: 'Менеджер',
  WAREHOUSE: 'Склад',
  DISPATCHER: 'Диспетчер',
  CLIENT: 'Клиент',
}

export const staffRoles: StaffRole[] = ['OWNER', 'MANAGER', 'WAREHOUSE', 'DISPATCHER']
