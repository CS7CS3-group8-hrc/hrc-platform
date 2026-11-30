import { Link } from 'react-router'

function NotFoundPage() {
  return (
    <div className="rounded-xl border border-border bg-surface p-8 text-center shadow-sm">
      <p className="text-lg font-semibold text-heading">Page not found</p>
      <p className="mt-1 text-sm text-heading/50">This address doesn't match any page.</p>
      <Link
        to="/network"
        className="mt-4 inline-block rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white"
      >
        Go to Network
      </Link>
    </div>
  )
}

export default NotFoundPage
