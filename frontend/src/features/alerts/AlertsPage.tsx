import { useEffect, useState } from 'react'
import { getAlerts, getHospitals } from '../../api'
import type { Alert, Hospital } from '../../api/types'
import EmptyState from '../../components/EmptyState'
import ErrorMessage from '../../components/ErrorMessage'
import Loading from '../../components/Loading'
import SectionHeading from '../../components/SectionHeading'
import StatCard from '../../components/StatCard'
import { hospitalName } from '../../lib/format'
import AlertItem from './AlertItem'

type SeverityFilter = Alert['severity'] | 'all'

// Lower number = more urgent, used for sorting
const severityOrder = { high: 0, medium: 1, low: 2 }

// UC-03 Respond to Bottleneck Alert
function AlertsPage() {
  const [alerts, setAlerts] = useState<Alert[] | null>(null)
  const [hospitals, setHospitals] = useState<Hospital[] | null>(null)
  const [error, setError] = useState(false)
  const [filter, setFilter] = useState<SeverityFilter>('all')

  useEffect(() => {
    Promise.all([getAlerts(), getHospitals()])
      .then(([alertData, hospitalData]) => {
        setAlerts(alertData)
        setHospitals(hospitalData)
      })
      .catch(() => setError(true))
  }, [])

  if (error) return <ErrorMessage text="Could not load alerts." />
  if (!alerts || !hospitals) return <Loading />
  if (alerts.length === 0) return <EmptyState text="No active alerts." />

  const count = (severity: Alert['severity']) => alerts.filter(a => a.severity === severity).length

  // Copy before sorting: .sort() changes the list, and state must not be changed directly.
  // Most urgent first; same urgency → newest first.
  const visibleAlerts = [...alerts]
    .filter(a => filter === 'all' || a.severity === filter)
    .sort(
      (a, b) =>
        severityOrder[a.severity] - severityOrder[b.severity] ||
        b.createdAt.localeCompare(a.createdAt),
    )

  return (
    <div className="space-y-8">
      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard label="High" value={count('high')} />
        <StatCard label="Medium" value={count('medium')} />
        <StatCard label="Low" value={count('low')} />
      </section>

      <section>
        <div className="flex items-start justify-between gap-4">
          <SectionHeading>Active alerts</SectionHeading>
          <label className="flex items-center gap-2 text-sm text-heading/60">
            Severity
            <select
              value={filter}
              onChange={e => setFilter(e.target.value as SeverityFilter)}
              className="rounded-lg border border-border bg-surface px-3 py-1.5 text-sm text-heading"
            >
              <option value="all">All</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </label>
        </div>

        {visibleAlerts.length === 0 ? (
          <EmptyState text="No alerts with this severity." />
        ) : (
          <div className="space-y-3">
            {visibleAlerts.map(alert => (
              <AlertItem
                key={alert.id}
                alert={alert}
                hospitalName={hospitalName(hospitals, alert.hospitalId)}
              />
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

export default AlertsPage
