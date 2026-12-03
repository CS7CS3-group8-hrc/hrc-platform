// Who can open which page. Placeholder rules for practice: confirm the real roles and
// permissions with the team. The backend must still check every request; hiding a page is not security.
import type { Role } from '../api/types'

const allRoles: Role[] = [
  'incident_commander',
  'bed_manager',
  'icu_consultant',
  'ambulance_dispatcher',
  'hospital_manager',
]

export const pageAccess: Record<string, Role[]> = {
  '/network': allRoles,
  '/alerts': allRoles,
  '/dispatch': ['ambulance_dispatcher', 'incident_commander'],
  '/approvals': ['incident_commander', 'hospital_manager', 'icu_consultant'],
  '/ping': ['incident_commander', 'hospital_manager', 'icu_consultant'],
}

export function canAccess(role: Role, path: string): boolean {
  return pageAccess[path]?.includes(role) ?? false
}

export const roleLabels: Record<Role, string> = {
  incident_commander: 'Regional Incident Commander',
  bed_manager: 'Bed Manager',
  icu_consultant: 'ICU Consultant',
  ambulance_dispatcher: 'Ambulance Dispatcher',
  hospital_manager: 'Hospital Manager',
}
