import {
  apiRequest,
  clearAccessToken,
  getAccessToken,
  setAccessToken,
} from './client'
import type {
  AuthResponse,
  LoginRequest,
  LoginResponse,
  RegisterRequest,
  User,
} from '../types/auth'

export async function register(
  data: RegisterRequest,
): Promise<AuthResponse> {
  const response = await apiRequest<AuthResponse>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(data),
  })

  setAccessToken(response.access_token)

  return response
}

export async function login(
  data: LoginRequest,
): Promise<LoginResponse> {
  const response = await apiRequest<LoginResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(data),
  })

  setAccessToken(response.access_token)

  return response
}

export async function getCurrentUser(): Promise<User> {
  return apiRequest<User>('/auth/me', {
    authenticated: true,
  })
}

export function logout(): void {
  clearAccessToken()
}

export function isAuthenticated(): boolean {
  return getAccessToken() !== null
}
