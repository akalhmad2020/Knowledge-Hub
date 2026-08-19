export type MembershipRole = 'owner' | 'admin' | 'member'

export interface Membership {
  id: string
  tenant_id: string
  user_id: string
  role: MembershipRole
}
