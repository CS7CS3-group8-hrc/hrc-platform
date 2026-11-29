import { Navigate, Outlet, useLocation } from 'react-router'
import { useAuth } from './authContext'

// Signed out → go to /login, remembering where you wanted to go
function RequireAuth() {
  const { user } = useAuth()
  const location = useLocation()

  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <Outlet />
}

export default RequireAuth
