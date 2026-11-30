import { Outlet, useLocation } from 'react-router'
import EmptyState from '../components/EmptyState'
import { canAccess } from './access'
import { useAuth } from './authContext'

// Shows the page only if the user's role may open it, even when the URL is typed directly
function RequireAccess() {
  const { user } = useAuth()
  const { pathname } = useLocation()

  if (!user || !canAccess(user.role, pathname)) {
    return <EmptyState text="You don't have access to this page." />
  }
  return <Outlet />
}

export default RequireAccess
