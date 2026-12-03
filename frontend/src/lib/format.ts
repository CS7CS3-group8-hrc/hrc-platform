// Small helpers used by several pages
import type { Hospital } from '../api/types'

// Find a hospital's name from its id
export function hospitalName(hospitals: Hospital[], id: string | null): string {
  if (!id) return '—'
  return hospitals.find(h => h.id === id)?.name ?? 'Unknown hospital'
}

// '2026-11-29T09:10:00Z' → a readable local date and time
export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString()
}
