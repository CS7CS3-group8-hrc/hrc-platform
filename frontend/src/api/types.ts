export type Hospital = {
  id: string
  name: string
  totalBeds: number
  availableBeds: number
  address?: string
  phoneNumber?: string
  email?: string
  website?: string
  createdAt?: string
  updatedAt?: string
}

export type Ambulance = {
  id: string
  status: 'AVAILABLE' | 'TRANSPORTING' | 'AT_HOSPITAL'
  destinationHospitalId: string | null
  hospitalId?: string
  vehicleNumber?: string
  driverName?: string
  driverPhoneNumber?: string
  createdAt?: string
  updatedAt?: string
}

export type Patient = {
  ref: string
  priority: 'low' | 'medium' | 'high'
  id?: string
  name?: string
  age?: number
  gender?: string
  address?: string
  phoneNumber?: string
  email?: string
  createdAt?: string
  updatedAt?: string
}

export type Alert = {
  id: string
  hospitalId: string
  message: string
  severity: 'high' | 'medium' | 'low'
  createdAt: string
}

// Placeholder role names, based on the actors in the use case diagram. Confirm with the Keycloak owner.
export type Role =
  | 'incident_commander'
  | 'bed_manager'
  | 'icu_consultant'
  | 'ambulance_dispatcher'
  | 'hospital_manager'

export type User = {
  id: string
  name: string
  role: Role
}

// A recommendation waiting for a human decision (UC-10). One kind per use case that needs approval.
export type Recommendation = {
  id: string
  kind:
    | 'patient_placement' // UC-04
    | 'patient_transfer' // UC-05
    | 'icu_allocation' // UC-06
    | 'theatre_reallocation' // UC-08
    | 'node_management' // UC-09
  hospitalId: string
  summary: string
  explanation: string
  status: 'pending' | 'approved' | 'rejected'
  createdAt: string
}

export type Dispatch = {
  id: string
  patientRef: string
  ambulanceId: string
  destinationHospitalId: string
  createdAt: string
}

// What the dispatch form sends: a Dispatch without the fields the server creates
export type NewDispatch = Omit<Dispatch, 'id' | 'createdAt'>
