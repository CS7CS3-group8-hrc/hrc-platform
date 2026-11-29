import type { Alert } from '../../api/types'
import Badge, { type BadgeTone } from '../../components/Badge'
import { formatDateTime } from '../../lib/format'

// One colour per severity
const severityTones: Record<Alert['severity'], BadgeTone> = {
  high: 'red',
  medium: 'amber',
  low: 'blue',
}

function AlertItem({ alert, hospitalName }: { alert: Alert; hospitalName: string }) {
  return (
    <div className="flex items-start gap-4 rounded-xl border border-border bg-surface p-4 shadow-sm">
      <Badge tone={severityTones[alert.severity]}>{alert.severity.toUpperCase()}</Badge>

      <div className="flex-1">
        <p className="font-medium text-heading">{hospitalName}</p>
        <p className="text-sm text-heading/60">{alert.message}</p>
      </div>

      <p className="text-xs text-heading/50">{formatDateTime(alert.createdAt)}</p>
    </div>
  )
}

export default AlertItem
