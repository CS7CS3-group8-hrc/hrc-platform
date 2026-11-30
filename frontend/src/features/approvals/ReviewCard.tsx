import { useState } from 'react'
import type { Recommendation } from '../../api/types'
import Badge, { type BadgeTone } from '../../components/Badge'
import ErrorMessage from '../../components/ErrorMessage'
import { formatDateTime } from '../../lib/format'

const kindLabels: Record<Recommendation['kind'], string> = {
  patient_placement: 'Patient placement',
  patient_transfer: 'Patient transfer',
  icu_allocation: 'ICU allocation',
  theatre_reallocation: 'Theatre reallocation',
  node_management: 'Network node',
}

const statusTones: Record<Recommendation['status'], BadgeTone> = {
  pending: 'amber',
  approved: 'green',
  rejected: 'grey',
}

type Props = {
  recommendation: Recommendation
  hospitalName: string
  onDecide: (id: string, decision: 'approved' | 'rejected') => Promise<void>
}

// UC-10 Review and Approve Recommendation. Reusable for every kind of recommendation.
function ReviewCard({ recommendation, hospitalName, onDecide }: Props) {
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const isPending = recommendation.status === 'pending'

  async function decide(decision: 'approved' | 'rejected') {
    setError(null)
    setSaving(true)
    try {
      await onDecide(recommendation.id, decision)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the decision.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Badge tone="teal">{kindLabels[recommendation.kind]}</Badge>
          <span className="text-sm text-heading/50">{hospitalName}</span>
        </div>
        <Badge tone={statusTones[recommendation.status]}>{recommendation.status}</Badge>
      </div>

      <p className="mt-4 font-medium text-heading">{recommendation.summary}</p>
      <p className="mt-1 text-sm text-heading/60">
        <span className="font-medium">Why: </span>
        {recommendation.explanation}
      </p>
      <p className="mt-2 text-xs text-heading/50">{formatDateTime(recommendation.createdAt)}</p>

      {error && (
        <div className="mt-4">
          <ErrorMessage text={error} />
        </div>
      )}

      {isPending && (
        <div className="mt-4 flex gap-3">
          <button
            type="button"
            onClick={() => decide('approved')}
            disabled={saving}
            className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
          >
            {saving ? 'Saving...' : 'Approve'}
          </button>
          <button
            type="button"
            onClick={() => decide('rejected')}
            disabled={saving}
            className="rounded-lg border border-border px-4 py-2 text-sm font-medium text-heading transition hover:bg-page disabled:opacity-50"
          >
            Reject
          </button>
        </div>
      )}
    </div>
  )
}

export default ReviewCard
