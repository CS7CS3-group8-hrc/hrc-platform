// The one Keycloak instance for the app. Sign-in uses the Authorization Code flow with PKCE:
// the browser is sent to Keycloak's login page and comes back with a short-lived JWT access token.
import Keycloak, { type KeycloakTokenParsed } from 'keycloak-js'
import type { Role, User } from '../api/types'

export const keycloak = new Keycloak({
  url: import.meta.env.VITE_KEYCLOAK_URL ?? 'http://localhost:8180',
  realm: import.meta.env.VITE_KEYCLOAK_REALM ?? 'hrc',
  clientId: import.meta.env.VITE_KEYCLOAK_CLIENT_ID ?? 'hrc-frontend',
})

// keycloak.init() may only run once, but React StrictMode mounts effects twice in dev
let initPromise: Promise<boolean> | null = null

export function initKeycloak(): Promise<boolean> {
  initPromise ??= keycloak.init({
    onLoad: 'check-sso', // signed in already? pick up the session quietly, else stay signed out
    pkceMethod: 'S256',
    silentCheckSsoRedirectUri: `${window.location.origin}/silent-check-sso.html`,
    checkLoginIframe: false,
  })
  return initPromise
}

// A fresh access token for API calls: refreshed when it has under 30 seconds left
export async function getAccessToken(): Promise<string | undefined> {
  if (!keycloak.authenticated) return undefined
  try {
    await keycloak.updateToken(30)
  } catch {
    // Refresh token expired or session ended in Keycloak: sign in again
    await keycloak.login()
  }
  return keycloak.token
}

// Most senior first: if a user has several roles, the app uses the first one found here
const knownRoles: Role[] = [
  'incident_commander',
  'hospital_manager',
  'icu_consultant',
  'bed_manager',
  'ambulance_dispatcher',
]

type HrcToken = KeycloakTokenParsed & {
  roles?: string[]
  name?: string
  preferred_username?: string
}

// Builds the app's User from the JWT. Null if the account has no HRC role.
export function userFromToken(): User | null {
  const token = keycloak.tokenParsed as HrcToken | undefined
  if (!token?.sub) return null

  const roles = token.roles ?? token.realm_access?.roles ?? []
  const role = knownRoles.find(r => roles.includes(r))
  if (!role) return null

  return { id: token.sub, name: token.name ?? token.preferred_username ?? 'User', role }
}
