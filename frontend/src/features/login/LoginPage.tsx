import { Navigate, useLocation } from 'react-router'
import { useAuth } from '../../auth/authContext'
import ErrorMessage from '../../components/ErrorMessage'
import Loading from '../../components/Loading'

// Sign-in goes through Keycloak; this page only sends the user there.
function LoginPage() {
  const { ready, user, error, login, logout } = useAuth()
  const location = useLocation()

  // Where to go after signing in: the page the user tried to open, or Network
  const from = (location.state as { from?: string } | null)?.from ?? '/network'

  if (user) return <Navigate to={from} replace />

  return (
    <div className="flex min-h-screen items-center justify-center bg-page p-6">
      <div className="w-full max-w-md rounded-xl border border-border bg-surface p-8 shadow-sm">
        <p className="text-lg font-semibold text-heading">HRC</p>
        <p className="text-sm text-heading/50">Resource Coordination</p>

        <h1 className="mt-6 text-xl font-semibold text-heading">Sign in</h1>
        <p className="mt-1 text-sm text-heading/50">
          You'll be taken to the HRC sign-in page (Keycloak).
        </p>

        <div className="mt-6 space-y-3">
          {!ready && <Loading />}
          {error && <ErrorMessage text={error} />}
          {ready && (
            <button
              type="button"
              onClick={() => login(from)}
              className="block w-full rounded-lg bg-primary px-4 py-3 text-sm font-medium text-white shadow-sm transition hover:opacity-90"
            >
              Sign in with Keycloak
            </button>
          )}
          {/* Signed in to Keycloak but no HRC role: let them switch account */}
          {ready && error && (
            <button
              type="button"
              onClick={logout}
              className="block w-full rounded-lg border border-border px-4 py-2 text-sm text-heading transition hover:bg-page"
            >
              Use a different account
            </button>
          )}
        </div>
      </div>
    </div>
  )
}

export default LoginPage
