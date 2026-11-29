import { useEffect, useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router'
import { getTestUsers } from '../../api'
import type { User } from '../../api/types'
import { roleLabels } from '../../auth/access'
import { useAuth } from '../../auth/authContext'
import ErrorMessage from '../../components/ErrorMessage'
import Loading from '../../components/Loading'

// Practice sign-in: pick a test user. No passwords. Real sign-in will redirect to Keycloak.
function LoginPage() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [users, setUsers] = useState<User[] | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    getTestUsers()
      .then(setUsers)
      .catch(() => setError(true))
  }, [])

  // Where to go after signing in: the page the user tried to open, or Network
  const from = (location.state as { from?: string } | null)?.from ?? '/network'

  if (user) return <Navigate to={from} replace />

  function handleSelect(selected: User) {
    login(selected)
    navigate(from, { replace: true })
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-page p-6">
      <div className="w-full max-w-md rounded-xl border border-border bg-surface p-8 shadow-sm">
        <p className="text-lg font-semibold text-heading">HRC</p>
        <p className="text-sm text-heading/50">Resource Coordination</p>

        <h1 className="mt-6 text-xl font-semibold text-heading">Sign in</h1>
        <p className="mt-1 text-sm text-heading/50">
          Practice mode: choose a test user. Real sign-in will use Keycloak.
        </p>

        <div className="mt-6 space-y-2">
          {error && <ErrorMessage text="Could not load test users." />}
          {!error && !users && <Loading />}
          {users?.map(testUser => (
            <button
              key={testUser.id}
              type="button"
              onClick={() => handleSelect(testUser)}
              className="block w-full rounded-lg border border-border px-4 py-3 text-left transition hover:border-primary hover:bg-primary-soft"
            >
              <span className="block text-sm font-medium text-heading">{testUser.name}</span>
              <span className="block text-xs text-heading/50">{roleLabels[testUser.role]}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}

export default LoginPage
