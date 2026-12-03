import { Navigate, Outlet, useLocation } from 'react-router'
import Loading from '../components/Loading'
import { useAuth } from './authContext'

// Signed out → go to /login, remembering where you wanted to go
function RequireAuth() {
  const { ready, user } = useAuth()
  const location = useLocation()

  if (!ready) return <Loading />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <Outlet />
}

export default RequireAuth
