import type { Ambulance, Hospital } from '../../api/types'
import Badge, { type BadgeTone } from '../../components/Badge'
import { hospitalName } from '../../lib/format'

const statusTones: Record<Ambulance['status'], BadgeTone> = {
  AVAILABLE: 'green',
  TRANSPORTING: 'amber',
  AT_HOSPITAL: 'blue',
}

const statusLabels: Record<Ambulance['status'], string> = {
  AVAILABLE: 'Available',
  TRANSPORTING: 'Transporting',
  AT_HOSPITAL: 'At hospital',
}

function AmbulanceTable({ ambulances, hospitals }: { ambulances: Ambulance[]; hospitals: Hospital[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-border bg-surface shadow-sm">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-border text-xs uppercase tracking-wide text-heading/50">
          <tr>
            <th className="px-4 py-3 font-medium">Ambulance</th>
            <th className="px-4 py-3 font-medium">Status</th>
            <th className="px-4 py-3 font-medium">Destination</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {ambulances.map(a => (
            <tr key={a.id}>
              <td className="px-4 py-3 font-medium text-heading">{a.id}</td>
              <td className="px-4 py-3">
                <Badge tone={statusTones[a.status]}>{statusLabels[a.status]}</Badge>
              </td>
              <td className="px-4 py-3 text-heading/60">
                {hospitalName(hospitals, a.destinationHospitalId)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default AmbulanceTable
