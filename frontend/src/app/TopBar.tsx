import { useLocation } from 'react-router'

const titles: Record<string, { title: string; subtitle: string }> = {
  '/network': { title: 'Network Capacity', subtitle: 'Beds and ambulances across the region' },
  '/alerts': { title: 'Bottleneck Alerts', subtitle: 'Most urgent first' },
  '/dispatch': { title: 'Dispatch Console', subtitle: 'Place patients and send ambulances' },
  '/approvals': { title: 'Pending Approvals', subtitle: 'Recommendations waiting for a decision' },
  '/ping': { title: 'Ping an Agent', subtitle: 'Check that the hospital agents are reachable' },
}

function TopBar() {
  const { pathname } = useLocation()
  const page = titles[pathname] ?? { title: 'Page not found', subtitle: '' }

  return (
    <header className="flex items-center justify-between border-b border-border bg-surface px-8 py-5">
      <div>
        <h1 className="text-xl font-semibold text-heading">{page.title}</h1>
        {page.subtitle && <p className="text-sm text-heading/50">{page.subtitle}</p>}
      </div>

      {/* Change back to "Live" once real data is connected */}
      <span className="rounded-full bg-amber-100 px-3 py-1 text-xs font-medium text-amber-700">
        Mock data
      </span>
    </header>
  )
}

export default TopBar
