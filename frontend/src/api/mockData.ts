// Made-up data for building the UI. Do not put real patient or staff details here.
import type { Alert, Ambulance, Hospital, Patient, Recommendation, User } from './types'

export const mockHospitals: Hospital[] = [
  { id: 'h1', name: 'Hospital A', totalBeds: 100, availableBeds: 12 },
  { id: 'h2', name: 'Hospital B', totalBeds: 80, availableBeds: 0 },
  { id: 'h3', name: 'Hospital C', totalBeds: 150, availableBeds: 34 },
  { id: 'h4', name: 'Hospital D', totalBeds: 110, availableBeds: 31 },
]

export const mockAmbulances: Ambulance[] = [
  { id: 'A-01', status: 'AVAILABLE', destinationHospitalId: null },
  { id: 'A-02', status: 'TRANSPORTING', destinationHospitalId: 'h1' },
  { id: 'A-03', status: 'AT_HOSPITAL', destinationHospitalId: 'h3' },
]

export const mockPatients: Patient[] = [
  { ref: 'P-001', priority: 'high' },
  { ref: 'P-002', priority: 'medium' },
  { ref: 'P-003', priority: 'low' },
]

export const mockAlerts: Alert[] = [
  { id: 'AL-001', hospitalId: 'h1', message: 'Low bed availability', severity: 'high', createdAt: '2023-01-01T00:00:00Z' },
  { id: 'AL-002', hospitalId: 'h2', message: 'Maintenance required', severity: 'medium', createdAt: '2023-01-02T00:00:00Z' },
  { id: 'AL-003', hospitalId: 'h3', message: 'Supply shortage', severity: 'low', createdAt: '2023-01-03T00:00:00Z' },
]

export const mockRecommendations: Recommendation[] = [
  {
    id: 'R-001',
    kind: 'patient_placement',
    hospitalId: 'h3',
    summary: 'Place incoming high-priority patient at Hospital C ED',
    explanation: 'Hospital C has the most free beds within 15 minutes of the incident.',
    status: 'pending',
    createdAt: '2026-11-29T09:10:00Z',
  },
  {
    id: 'R-002',
    kind: 'patient_transfer',
    hospitalId: 'h4',
    summary: 'Transfer one stable patient from Hospital B to Hospital D',
    explanation: 'Hospital B is full; Hospital D has 31 free general beds.',
    status: 'pending',
    createdAt: '2026-11-29T09:25:00Z',
  },
  {
    id: 'R-003',
    kind: 'icu_allocation',
    hospitalId: 'h1',
    summary: 'Open 2 surge ICU beds at Hospital A',
    explanation: 'ICU demand is forecast to exceed capacity in the next 4 hours.',
    status: 'pending',
    createdAt: '2026-11-29T09:40:00Z',
  },
]

// Test accounts for the practice sign-in. Fake names only.
export const mockUsers: User[] = [
  { id: 'u1', name: 'Test Commander', role: 'incident_commander' },
  { id: 'u2', name: 'Test Bed Manager', role: 'bed_manager' },
  { id: 'u3', name: 'Test ICU Consultant', role: 'icu_consultant' },
  { id: 'u4', name: 'Test Dispatcher', role: 'ambulance_dispatcher' },
  { id: 'u5', name: 'Test Hospital Manager', role: 'hospital_manager' },
]
