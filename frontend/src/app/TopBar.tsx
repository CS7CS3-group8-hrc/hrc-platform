import { useLocation } from 'react-router'

const titles: Record<string, { title: string; subtitle: string }> = {
  '/network': { title: 'Network Capacity', subtitle: 'Beds and ambulances across the region' },
  '/alerts': { title: 'Bottleneck Alerts', subtitle: 'Most urgent first' },
  '/dispatch': { title: 'Dispatch Console', subtitle: 'Place patients and send ambulances' },
  '/approvals': { title: 'Pending Approvals', subtitle: 'Recommendations waiting for a decision' },
  '/ping': { title: 'Ping an Agent', subtitle: 'Check that the agents and AI services are reachable' },
}

// Pages that show real backend data; every other page still uses mock data
const livePages = ['/ping']

function TopBar() {
  const { pathname } = useLocation()
  const page = titles[pathname] ?? { title: 'Page not found', subtitle: '' }

  return (
    <header className="flex items-center justify-between border-b border-border bg-surface px-8 py-5">
      <div>
        <h1 className="text-xl font-semibold text-heading">{page.title}</h1>
        {page.subtitle && <p className="text-sm text-heading/50">{page.subtitle}</p>}
      </div>

      {/* Add a page here once its data comes from the real backend instead of mockData.ts */}
      <span
        className={`rounded-full px-3 py-1 text-xs font-medium ${
          livePages.includes(pathname) ? 'bg-green-100 text-green-700' : 'bg-amber-100 text-amber-700'
        }`}
      >
        {livePages.includes(pathname) ? 'Live' : 'Mock data'}
      </span>
    </header>
  )
}

export default TopBar
