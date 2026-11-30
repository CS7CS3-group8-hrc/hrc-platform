import { useState, type FormEvent } from 'react'
import type { Ambulance, Hospital, NewDispatch, Patient } from '../../api/types'
import ErrorMessage from '../../components/ErrorMessage'

type Props = {
  patients: Patient[]
  ambulances: Ambulance[]
  hospitals: Hospital[]
  onSubmit: (input: NewDispatch) => Promise<void>
}

const selectClass =
  'mt-1 block w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-heading disabled:opacity-50'

// UC-04 Place Emergency Patient: choose a patient, a free ambulance and a hospital with beds
function DispatchForm({ patients, ambulances, hospitals, onSubmit }: Props) {
  const [patientRef, setPatientRef] = useState('')
  const [ambulanceId, setAmbulanceId] = useState('')
  const [hospitalId, setHospitalId] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  // Only offer choices that can actually be used
  const freeAmbulances = ambulances.filter(a => a.status === 'AVAILABLE')
  const hospitalsWithBeds = hospitals.filter(h => h.availableBeds > 0)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault() // stop the browser reloading the page

    if (!patientRef || !ambulanceId || !hospitalId) {
      setError('Choose a patient, an ambulance and a destination.')
      return
    }

    setError(null)
    setSaving(true)
    try {
      await onSubmit({ patientRef, ambulanceId, destinationHospitalId: hospitalId })
      setPatientRef('')
      setAmbulanceId('')
      setHospitalId('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create the dispatch.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-4 rounded-xl border border-border bg-surface p-6 shadow-sm"
    >
      <h2 className="text-lg font-semibold text-heading">New dispatch</h2>

      <label className="block text-sm font-medium text-heading">
        Patient
        <select
          value={patientRef}
          onChange={e => setPatientRef(e.target.value)}
          disabled={saving}
          className={selectClass}
        >
          <option value="">Select a waiting patient</option>
          {patients.map(p => (
            <option key={p.ref} value={p.ref}>
              {p.ref} ({p.priority} priority)
            </option>
          ))}
        </select>
      </label>

      <label className="block text-sm font-medium text-heading">
        Ambulance
        <select
          value={ambulanceId}
          onChange={e => setAmbulanceId(e.target.value)}
          disabled={saving}
          className={selectClass}
        >
          <option value="">Select an available ambulance</option>
          {freeAmbulances.map(a => (
            <option key={a.id} value={a.id}>
              {a.id}
            </option>
          ))}
        </select>
      </label>

      <label className="block text-sm font-medium text-heading">
        Destination hospital
        <select
          value={hospitalId}
          onChange={e => setHospitalId(e.target.value)}
          disabled={saving}
          className={selectClass}
        >
          <option value="">Select a hospital with free beds</option>
          {hospitalsWithBeds.map(h => (
            <option key={h.id} value={h.id}>
              {h.name} ({h.availableBeds} free beds)
            </option>
          ))}
        </select>
      </label>

      {error && <ErrorMessage text={error} />}

      <button
        type="submit"
        disabled={saving}
        className="w-full rounded-lg bg-primary px-4 py-2.5 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
      >
        {saving ? 'Dispatching...' : 'Dispatch ambulance'}
      </button>
    </form>
  )
}

export default DispatchForm
