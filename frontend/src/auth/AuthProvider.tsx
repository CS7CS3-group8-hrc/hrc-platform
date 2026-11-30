import { useState, type ReactNode } from 'react'
import type { User } from '../api/types'
import { AuthContext } from './authContext'

// PRACTICE ONLY, not secure: the chosen test user is kept in localStorage so a refresh keeps
// you signed in. Real sign-in will redirect to Keycloak and the backend will check tokens.
const STORAGE_KEY = 'hrc.mockUser'

function readStoredUser(): User | null {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    return saved ? (JSON.parse(saved) as User) : null
  } catch {
    return null
  }
}

function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(readStoredUser)

  function login(newUser: User) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(newUser))
    setUser(newUser)
  }

  function logout() {
    localStorage.removeItem(STORAGE_KEY)
    setUser(null)
  }

  return <AuthContext value={{ user, login, logout }}>{children}</AuthContext>
}

export default AuthProvider
