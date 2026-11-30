import { useEffect, useState } from 'react'
import { decideRecommendation, getHospitals, getRecommendations } from '../../api'
import type { Hospital, Recommendation } from '../../api/types'
import EmptyState from '../../components/EmptyState'
import ErrorMessage from '../../components/ErrorMessage'
import Loading from '../../components/Loading'
import SectionHeading from '../../components/SectionHeading'
import StatCard from '../../components/StatCard'
import { hospitalName } from '../../lib/format'
import ReviewCard from './ReviewCard'

// UC-10 Review and Approve Recommendation
function ApprovalPage() {
  const [recommendations, setRecommendations] = useState<Recommendation[] | null>(null)
  const [hospitals, setHospitals] = useState<Hospital[] | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    Promise.all([getRecommendations(), getHospitals()])
      .then(([recommendationData, hospitalData]) => {
        setRecommendations(recommendationData)
        setHospitals(hospitalData)
      })
      .catch(() => setError(true))
  }, [])

  // Save the decision, then replace that one item in the list with the updated version
  async function handleDecide(id: string, decision: 'approved' | 'rejected') {
    const updated = await decideRecommendation(id, decision)
    setRecommendations(current => current?.map(r => (r.id === id ? updated : r)) ?? null)
  }

  if (error) return <ErrorMessage text="Could not load recommendations." />
  if (!recommendations || !hospitals) return <Loading />

  const pending = recommendations.filter(r => r.status === 'pending')
  const decided = recommendations.filter(r => r.status !== 'pending')

  const renderCard = (r: Recommendation) => (
    <ReviewCard
      key={r.id}
      recommendation={r}
      hospitalName={hospitalName(hospitals, r.hospitalId)}
      onDecide={handleDecide}
    />
  )

  return (
    <div className="space-y-8">
      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Pending" value={pending.length} />
        <StatCard label="Approved" value={decided.filter(r => r.status === 'approved').length} />
        <StatCard label="Rejected" value={decided.filter(r => r.status === 'rejected').length} />
      </section>

      <section>
        <SectionHeading>Waiting for a decision</SectionHeading>
        {pending.length === 0 ? (
          <EmptyState text="Nothing to review right now." />
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">{pending.map(renderCard)}</div>
        )}
      </section>

      {decided.length > 0 && (
        <section>
          <SectionHeading>Decided</SectionHeading>
          <div className="grid gap-4 lg:grid-cols-2">{decided.map(renderCard)}</div>
        </section>
      )}
    </div>
  )
}

export default ApprovalPage
