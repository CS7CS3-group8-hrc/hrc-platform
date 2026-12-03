import { NavLink } from 'react-router'
import { canAccess, roleLabels } from '../auth/access'
import { useAuth } from '../auth/authContext'

const links = [
  { to: '/network', label: 'Network' },
  { to: '/alerts', label: 'Alerts' },
  { to: '/dispatch', label: 'Dispatch' },
  { to: '/approvals', label: 'Approvals' },
  { to: '/ping', label: 'Ping' },
]

function Sidebar() {
  const { user, logout } = useAuth()
  if (!user) return null

  // Only show links the user's role may open
  const visibleLinks = links.filter(link => canAccess(user.role, link.to))

  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-border bg-surface">
      <div className="border-b border-border px-6 py-5">
        <p className="text-lg font-semibold text-heading">HRC</p>
        <p className="text-xs text-heading/50">Resource Coordination</p>
      </div>

      <nav className="flex-1 p-4">
        <p className="px-4 pb-2 text-xs font-medium uppercase tracking-wide text-heading/50">
          Operations
        </p>
        <ul className="space-y-1">
          {visibleLinks.map(link => (
            <li key={link.to}>
              <NavLink
                to={link.to}
                className={({ isActive }) =>
                  `block rounded-lg px-4 py-2.5 text-sm transition ${
                    isActive
                      ? 'bg-primary font-medium text-white shadow-sm'
                      : 'text-heading hover:bg-primary-soft'
                  }`
                }
              >
                {link.label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <div className="border-t border-border p-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-heading text-sm font-medium text-white">
            {user.name[0]}
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-heading">{user.name}</p>
            <p className="truncate text-xs text-heading/50">{roleLabels[user.role]}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={logout}
          className="mt-3 w-full rounded-lg border border-border px-3 py-2 text-sm text-heading transition hover:bg-page"
        >
          Log out
        </button>
      </div>
    </aside>
  )
}

export default Sidebar
