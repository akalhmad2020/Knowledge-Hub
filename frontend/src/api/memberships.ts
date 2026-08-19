import { apiRequest } from './client'
import type { Membership } from '../types/membership'

export async function getMyMemberships(): Promise<Membership[]> {
  return apiRequest<Membership[]>('/memberships/me', {
    authenticated: true,
  })
}
