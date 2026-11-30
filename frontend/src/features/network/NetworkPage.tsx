import { useEffect, useState } from 'react'
import { getAmbulances, getHospitals } from '../../api'
import type { Ambulance, Hospital } from '../../api/types'
import EmptyState from '../../components/EmptyState'
import ErrorMessage from '../../components/ErrorMessage'
import Loading from '../../components/Loading'
import SectionHeading from '../../components/SectionHeading'
import StatCard from '../../components/StatCard'
import HospitalCard from './HospitalCard'

// UC-02 View Network Capacity
function NetworkPage() {
  const [hospitals, setHospitals] = useState<Hospital[] | null>(null)
  const [ambulances, setAmbulances] = useState<Ambulance[] | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    Promise.all([getHospitals(), getAmbulances()])
      .then(([hospitalData, ambulanceData]) => {
        setHospitals(hospitalData)
        setAmbulances(ambulanceData)
      })
      .catch(() => setError(true))
  }, [])

  if (error) return <ErrorMessage text="Could not load network data." />
  if (!hospitals || !ambulances) return <Loading />
  if (hospitals.length === 0) return <EmptyState text="No hospitals found." />

  const freeBeds = hospitals.reduce((sum, h) => sum + h.availableBeds, 0)
  const totalBeds = hospitals.reduce((sum, h) => sum + h.totalBeds, 0)
  const fullHospitals = hospitals.filter(h => h.availableBeds === 0).length
  const availableAmbulances = ambulances.filter(a => a.status === 'AVAILABLE').length

  return (
    <div className="space-y-8">
      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Free beds" value={`${freeBeds} / ${totalBeds}`} />
        <StatCard label="Hospitals full" value={fullHospitals} />
        <StatCard label="Ambulances available" value={`${availableAmbulances} / ${ambulances.length}`} />
      </section>

      <section>
        <SectionHeading>Hospitals</SectionHeading>
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {hospitals.map(hospital => (
            <HospitalCard key={hospital.id} hospital={hospital} />
          ))}
        </div>
      </section>
    </div>
  )
}

export default NetworkPage