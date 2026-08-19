const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ??
  'http://localhost:8000/api/v1'

const TOKEN_KEY = 'knowledgehub_access_token'

export function getAccessToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setAccessToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token)
}

export function clearAccessToken(): void {
  localStorage.removeItem(TOKEN_KEY)
}

interface RequestOptions extends RequestInit {
  authenticated?: boolean
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const {
    authenticated = false,
    headers,
    ...requestOptions
  } = options

  const requestHeaders = new Headers(headers)

  const isFormData =
    typeof FormData !== 'undefined' &&
    requestOptions.body instanceof FormData

  if (
    requestOptions.body &&
    !isFormData &&
    !requestHeaders.has('Content-Type')
  ) {
    requestHeaders.set(
      'Content-Type',
      'application/json',
    )
  }

  if (authenticated) {
    const token = getAccessToken()

    if (token) {
      requestHeaders.set(
        'Authorization',
        `Bearer ${token}`,
      )
    }
  }

  const response = await fetch(
    `${API_BASE_URL}${path}`,
    {
      ...requestOptions,
      headers: requestHeaders,
    },
  )

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`

    try {
      const data = await response.json()

      if (typeof data?.detail === 'string') {
        message = data.detail
      }
    } catch {
      // Response may not contain JSON.
    }

    throw new Error(message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return response.json() as Promise<T>
}
