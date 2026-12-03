import { createContext, useContext } from 'react'
import type { User } from '../api/types'

export type AuthContextValue = {
  ready: boolean // false until Keycloak has said whether there is a session
  user: User | null
  error: string | null
  login: (redirectPath?: string) => void // goes to the Keycloak login page
  logout: () => void // ends the Keycloak session too
}

export const AuthContext = createContext<AuthContextValue | null>(null)

// Use this in any component to get the signed-in user, login and logout
export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside AuthProvider')
  return value
}
