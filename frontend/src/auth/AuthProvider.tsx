import { useEffect, useState, type ReactNode } from 'react'
import type { User } from '../api/types'
import { AuthContext } from './authContext'
import { initKeycloak, keycloak, userFromToken } from './keycloak'

// Sign-in is done by Keycloak. The JWT stays in memory only (never localStorage);
// the backend checks it on every API call.
function AuthProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false)
  const [user, setUser] = useState<User | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    function refreshUser() {
      if (!keycloak.authenticated) {
        setUser(null)
        return
      }
      const fromToken = userFromToken()
      setUser(fromToken)
      setError(fromToken ? null : 'Your account has no HRC role. Ask an administrator to assign one.')
    }

    keycloak.onAuthRefreshSuccess = refreshUser
    keycloak.onAuthLogout = () => setUser(null)
    keycloak.onTokenExpired = () => {
      keycloak.updateToken(30).catch(() => setUser(null))
    }

    initKeycloak()
      .then(refreshUser)
      .catch(() => setError('Could not reach the sign-in service (Keycloak).'))
      .finally(() => setReady(true))
  }, [])

  function login(redirectPath = '/network') {
    keycloak.login({ redirectUri: `${window.location.origin}${redirectPath}` })
  }

  function logout() {
    setUser(null)
    keycloak.logout({ redirectUri: `${window.location.origin}/login` })
  }

  return <AuthContext value={{ ready, user, error, login, logout }}>{children}</AuthContext>
}

export default AuthProvider
