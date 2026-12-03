// fetch() for the real backend: adds the Keycloak JWT as "Authorization: Bearer <token>".
// Use this when replacing a mock function in ./index.ts with a real call.
import { getAccessToken, keycloak } from '../auth/keycloak'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8080'

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = await getAccessToken()
  const headers = new Headers(init.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')

  const response = await fetch(`${API_URL}${path}`, { ...init, headers })

  if (response.status === 401) {
    // Token rejected (expired, revoked or wrong issuer): sign in again
    await keycloak.login()
    throw new Error('Your session has ended. Please sign in again.')
  }
  if (response.status === 403) throw new Error("You don't have permission to do that.")
  if (!response.ok) throw new Error(`Request failed (${response.status}).`)

  return (await response.json()) as T
}
