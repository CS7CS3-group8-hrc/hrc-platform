export type Hospital = {
  id: string
  name: string
  totalBeds: number
  availableBeds: number
  createdAt?: string
  updatedAt?: string
}

export type Ambulance = {
  id: string
  status: 'AVAILABLE' | 'TRANSPORTING' | 'AT_HOSPITAL'
  destinationHospitalId: string | null
  hospitalId?: string
  vehicleNumber?: string
  createdAt?: string
  updatedAt?: string
}

export type Patient = {
  ref: string
  priority: 'low' | 'medium' | 'high'
  id?: string
  age?: number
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

// ---------- Ping (central service: /api/ping) ----------

// What POST /api/ping sends. Matches PingRequest.java; all fields required.
export type PingRequest = {
  target: string // which agent to ping, e.g. 'emergency-department-agent'
  hospitalId: string
  text: string
}

// What POST /api/ping returns. Matches PingResponse.java.
// status 'PingSaved' means the agent replied (HTTP 200); anything else comes back as HTTP 504.
export type PingResponse = {
  correlationId: string
  status: string
  agent: string
  message: string | null // null when status is 'TIMEOUT'
}

// One row from GET /api/ping (last 20 pings). Matches PingLog.java.
export type PingLog = {
  id: number
  correlationId: string
  hospitalId: string
  target: string
  requestText: string
  status: string // 'SENT' until the agent replies
  replyMessage: string | null
  createdAt: string
  repliedAt: string | null
}

// What the dispatch form sends: a Dispatch without the fields the server creates
export type NewDispatch = Omit<Dispatch, 'id' | 'createdAt'>
