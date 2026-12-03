// The only place pages get data from. Mock data for now: when the backend is ready,
// replace the body of each function with a fetch() call. Pages stay the same.
import type {
  Alert,
  Ambulance,
  Dispatch,
  Hospital,
  NewDispatch,
  Patient,
  PingLog,
  PingRequest,
  PingResponse,
  Recommendation,
} from './types'
import {
  mockAlerts,
  mockAmbulances,
  mockHospitals,
  mockPatients,
  mockRecommendations,
} from './mockData'
import { apiFetch } from './http'

// Pretends to be a slow network, so you can see loading states
const delay = (ms: number) => new Promise(resolve => setTimeout(resolve, ms))

// In-memory copies, so changes (dispatches, approvals) last until the browser page is reloaded
let hospitals: Hospital[] = mockHospitals.map(h => ({ ...h }))
let ambulances: Ambulance[] = mockAmbulances.map(a => ({ ...a }))
let waitingPatients: Patient[] = mockPatients.map(p => ({ ...p }))
let recommendations: Recommendation[] = mockRecommendations.map(r => ({ ...r }))
let dispatches: Dispatch[] = []

// ---------- Network ----------

export async function getHospitals(): Promise<Hospital[]> {
  await delay(250)
  return hospitals
}

export async function getAmbulances(): Promise<Ambulance[]> {
  await delay(250)
  return ambulances
}

// ---------- Alerts ----------

export async function getAlerts(): Promise<Alert[]> {
  await delay(250)
  return mockAlerts
}

// ---------- Dispatch ----------

// Patients still waiting for an ambulance
export async function getPatients(): Promise<Patient[]> {
  await delay(150)
  return waitingPatients
}

export async function getDispatches(): Promise<Dispatch[]> {
  await delay(150)
  return dispatches
}

export async function createDispatch(input: NewDispatch): Promise<Dispatch> {
  await delay(400)

  // A real backend checks these too; the mock does it so the UI can show the errors
  const ambulance = ambulances.find(a => a.id === input.ambulanceId)
  if (!ambulance || ambulance.status !== 'AVAILABLE') {
    throw new Error('That ambulance is no longer available.')
  }
  const hospital = hospitals.find(h => h.id === input.destinationHospitalId)
  if (!hospital || hospital.availableBeds === 0) {
    throw new Error('That hospital has no free beds.')
  }
  if (!waitingPatients.some(p => p.ref === input.patientRef)) {
    throw new Error('That patient is no longer waiting.')
  }

  const dispatch: Dispatch = {
    ...input,
    id: `D-${String(dispatches.length + 1).padStart(3, '0')}`,
    createdAt: new Date().toISOString(),
  }

  // Replace items with updated copies instead of changing them in place
  dispatches = [dispatch, ...dispatches]
  waitingPatients = waitingPatients.filter(p => p.ref !== input.patientRef)
  ambulances = ambulances.map(
    (a): Ambulance =>
      a.id === input.ambulanceId
        ? { ...a, status: 'TRANSPORTING', destinationHospitalId: input.destinationHospitalId }
        : a,
  )
  hospitals = hospitals.map(
    (h): Hospital =>
      h.id === input.destinationHospitalId ? { ...h, availableBeds: h.availableBeds - 1 } : h,
  )

  return dispatch
}

// ---------- Approvals ----------

export async function getRecommendations(): Promise<Recommendation[]> {
  await delay(250)
  return recommendations
}

export async function decideRecommendation(
  id: string,
  decision: 'approved' | 'rejected',
): Promise<Recommendation> {
  await delay(400)

  const current = recommendations.find(r => r.id === id)
  if (!current) throw new Error('Recommendation not found.')
  if (current.status !== 'pending') throw new Error('This recommendation was already decided.')

  const updated: Recommendation = { ...current, status: decision }
  recommendations = recommendations.map(r => (r.id === id ? updated : r))
  return updated
}

// ---------- Signed-in user (real backend) ----------

// Who central thinks you are, read from your Keycloak JWT. Needs central and Keycloak running.
export type Me = { id: string; username: string; name: string; roles: string[]; tokenExpiresAt: string }

export async function getMe(): Promise<Me> {
  return apiFetch<Me>('/api/me')
}

// ---------- Ping (real backend) ----------

export function getPingLogs(): Promise<PingLog[]> {
  return apiFetch<PingLog[]>('/api/ping')
}

export function sendPing(input: PingRequest): Promise<PingResponse> {
  return apiFetch<PingResponse>('/api/ping', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}
