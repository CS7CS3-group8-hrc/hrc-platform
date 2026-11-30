import { useEffect, useState } from 'react'
import { createDispatch, getAmbulances, getDispatches, getHospitals, getPatients } from '../../api'
import type { Ambulance, Dispatch, Hospital, NewDispatch, Patient } from '../../api/types'
import EmptyState from '../../components/EmptyState'
import ErrorMessage from '../../components/ErrorMessage'
import Loading from '../../components/Loading'
import SectionHeading from '../../components/SectionHeading'
import StatCard from '../../components/StatCard'
import { formatDateTime, hospitalName } from '../../lib/format'
import AmbulanceTable from './AmbulanceTable'
import DispatchForm from './DispatchForm'

type DispatchData = {
  hospitals: Hospital[]
  ambulances: Ambulance[]
  patients: Patient[]
  dispatches: Dispatch[]
}

// UC-04 Place Emergency Patient (and the start of UC-18 Track Active Ambulance)
function DispatchPage() {
  const [data, setData] = useState<DispatchData | null>(null)
  const [error, setError] = useState(false)
  // Changing this number makes the effect run again, to reload after a dispatch
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    Promise.all([getHospitals(), getAmbulances(), getPatients(), getDispatches()])
      .then(([hospitals, ambulances, patients, dispatches]) =>
        setData({ hospitals, ambulances, patients, dispatches }),
      )
      .catch(() => setError(true))
  }, [reloadKey])

  // The form waits for this; if it throws, the form shows the error
  async function handleDispatch(input: NewDispatch) {
    await createDispatch(input)
    setReloadKey(k => k + 1)
  }

  if (error) return <ErrorMessage text="Could not load dispatch data." />
  if (!data) return <Loading />

  const { hospitals, ambulances, patients, dispatches } = data
  const freeAmbulances = ambulances.filter(a => a.status === 'AVAILABLE').length

  return (
    <div className="space-y-8">
      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Patients waiting" value={patients.length} />
        <StatCard label="Ambulances available" value={`${freeAmbulances} / ${ambulances.length}`} />
        <StatCard label="Dispatched this session" value={dispatches.length} />
      </section>

      <div className="grid gap-8 lg:grid-cols-[22rem_1fr]">
        <DispatchForm
          patients={patients}
          ambulances={ambulances}
          hospitals={hospitals}
          onSubmit={handleDispatch}
        />

        <div className="space-y-8">
          <section>
            <SectionHeading>Ambulances</SectionHeading>
            {ambulances.length === 0 ? (
              <EmptyState text="No ambulances." />
            ) : (
              <AmbulanceTable ambulances={ambulances} hospitals={hospitals} />
            )}
          </section>

          <section>
            <SectionHeading>Recent dispatches</SectionHeading>
            {dispatches.length === 0 ? (
              <EmptyState text="No dispatches yet." />
            ) : (
              <ul className="space-y-3">
                {dispatches.map(d => (
                  <li
                    key={d.id}
                    className="flex items-center justify-between gap-4 rounded-xl border border-border bg-surface p-4 text-sm shadow-sm"
                  >
                    <span className="text-heading">
                      <span className="font-medium">{d.ambulanceId}</span> → {d.patientRef} to{' '}
                      {hospitalName(hospitals, d.destinationHospitalId)}
                    </span>
                    <span className="text-xs text-heading/50">{formatDateTime(d.createdAt)}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </div>
  )
}

export default DispatchPage
