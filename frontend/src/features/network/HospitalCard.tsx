import type { Hospital } from '../../api/types'
import Badge from '../../components/Badge'

function HospitalCard({ hospital }: { hospital: Hospital }) {
  const isFull = hospital.availableBeds === 0
  const usedPercent = Math.round(
    ((hospital.totalBeds - hospital.availableBeds) / hospital.totalBeds) * 100,
  )

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-sm">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-heading">{hospital.name}</h2>
        {isFull && <Badge tone="red">Full</Badge>}
      </div>

      <p className="mt-4 text-3xl font-semibold text-heading">
        {hospital.availableBeds}
        <span className="text-base font-normal text-heading/50"> / {hospital.totalBeds}</span>
      </p>
      <p className="text-sm text-heading/50">Available beds</p>

      <div className="mt-4 h-2 rounded-full bg-page">
        <div
          className={`h-2 rounded-full ${isFull ? 'bg-red-500' : 'bg-primary'}`}
          style={{ width: `${usedPercent}%` }}
        />
      </div>
      <p className="mt-1 text-xs text-heading/50">{usedPercent}% occupied</p>
    </div>
  )
}

export default HospitalCard