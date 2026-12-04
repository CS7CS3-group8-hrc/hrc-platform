import { useEffect, useState, type FormEvent } from 'react'
import { getPingLogs, sendPing } from '../../api'
import type { PingLog, PingResponse } from '../../api/types'
import Badge, { type BadgeTone } from '../../components/Badge'
import EmptyState from '../../components/EmptyState'
import ErrorMessage from '../../components/ErrorMessage'
import Loading from '../../components/Loading'
import { formatDateTime } from '../../lib/format'

// Connection check: sends a ping from central to a hospital agent over Kafka and shows the reply.
// Uses the real backend (central on :8080) with the Keycloak token; other pages still use mock data.

// Only hospital H001 runs in the local Docker setup
const HOSPITAL_ID = 'H001'

// Every service that answers central's pings. The id must match AGENT in the service's config.py.
// Hospital agents only answer for their own hospital; regional services answer for any hospital.
const agentGroups = [
  {
    label: `Hospital ${HOSPITAL_ID} agents`,
    agents: [
      { id: 'emergency-department-agent', label: 'Emergency department' },
      { id: 'hospital-capacity-agent', label: 'Hospital capacity' },
      { id: 'icu-management-agent', label: 'ICU management' },
      { id: 'operating-theatre-agent', label: 'Operating theatre' },
      { id: 'patient-transfer-agent', label: 'Patient transfer' },
    ],
  },
  {
    label: 'Regional agents',
    agents: [
      { id: 'allocation-coordinator', label: 'Allocation coordinator' },
      { id: 'ambulance-coordination-agent', label: 'Ambulance coordination' },
      { id: 'emergency-coordination-agent', label: 'Emergency coordination' },
    ],
  },
  {
    label: 'AI services',
    agents: [
      { id: 'rag-service', label: 'RAG (policy search)' },
      { id: 'explanation-service', label: 'Explanation (RAG + LLM)' },
      { id: 'forecasting-service', label: 'Forecasting' },
    ],
  },
]

const agents = agentGroups.flatMap(g => g.agents)

// Every status central can store or return, from PingService.java and the agents' service.py
const statusTones: Record<string, BadgeTone> = {
  SENT: 'blue',
  PingSaved: 'green',
  PingFailed: 'red',
  TIMEOUT: 'amber',
  ERROR: 'red',
}

const statusLabels: Record<string, string> = {
  SENT: 'Waiting',
  PingSaved: 'Replied',
  PingFailed: 'Agent error',
  TIMEOUT: 'No reply',
  ERROR: 'Error',
}

function StatusBadge({ status }: { status: string }) {
  return <Badge tone={statusTones[status] ?? 'grey'}>{statusLabels[status] ?? status}</Badge>
}

function agentLabel(id: string): string {
  return agents.find(a => a.id === id)?.label ?? id
}

const fieldClass =
  'mt-1 block w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-heading disabled:opacity-50'

function PingPanel() {
  const [logs, setLogs] = useState<PingLog[] | null>(null)
  const [loadError, setLoadError] = useState(false)

  const [target, setTarget] = useState(agents[0].id)
  const [text, setText] = useState('hello')
  const [sending, setSending] = useState(false)
  const [result, setResult] = useState<PingResponse | null>(null)
  const [sendError, setSendError] = useState<string | null>(null)

  function loadLogs() {
    getPingLogs()
      .then(data => {
        setLogs(data)
        setLoadError(false)
      })
      .catch(() => setLoadError(true))
  }

  useEffect(loadLogs, [])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!text.trim()) {
      setSendError('Type a message to send.')
      return
    }

    setSending(true)
    setSendError(null)
    setResult(null)
    try {
      // Can take up to 5 seconds: central waits that long for the agent's reply
      setResult(await sendPing({ target, hospitalId: HOSPITAL_ID, text: text.trim() }))
    } catch (err) {
      setSendError(err instanceof Error ? err.message : 'Ping failed.')
    } finally {
      setSending(false)
      loadLogs()
    }
  }

  return (
    <section>

      <div className="grid gap-6 lg:grid-cols-3">
        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-xl border border-border bg-surface p-6 shadow-sm"
        >
          <h3 className="text-lg font-semibold text-heading">Ping an agent</h3>
          <p className="text-sm text-heading/50">Hospital {HOSPITAL_ID}</p>

          <label className="block text-sm font-medium text-heading">
            Agent
            <select
              value={target}
              onChange={e => setTarget(e.target.value)}
              disabled={sending}
              className={fieldClass}
            >
              {agentGroups.map(group => (
                <optgroup key={group.label} label={group.label}>
                  {group.agents.map(a => (
                    <option key={a.id} value={a.id}>
                      {a.label}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </label>

          <label className="block text-sm font-medium text-heading">
            Message
            <input
              type="text"
              value={text}
              onChange={e => setText(e.target.value)}
              disabled={sending}
              maxLength={200}
              className={fieldClass}
            />
          </label>

          {sendError && <ErrorMessage text={sendError} />}

          {result && (
            <div role="status" className="space-y-1 rounded-lg bg-page px-4 py-3 text-sm">
              <StatusBadge status={result.status} />
              <p className="text-heading">
                {result.message ?? 'The agent did not reply in time. Is it running?'}
              </p>
            </div>
          )}

          <button
            type="submit"
            disabled={sending}
            className="w-full rounded-lg bg-primary px-4 py-2.5 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
          >
            {sending ? 'Waiting for reply...' : 'Send ping'}
          </button>
        </form>

        <div className="lg:col-span-2">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-sm font-medium text-heading">Recent pings</h3>
            <button
              type="button"
              onClick={loadLogs}
              className="text-sm font-medium text-primary hover:underline"
            >
              Refresh
            </button>
          </div>

          {loadError ? (
            <ErrorMessage text="Could not reach the central service. Is the backend running on port 8080?" />
          ) : !logs ? (
            <Loading />
          ) : logs.length === 0 ? (
            <EmptyState text="No pings yet. Send one to check the connection." />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-border bg-surface shadow-sm">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-border text-xs uppercase tracking-wide text-heading/50">
                  <tr>
                    <th className="px-4 py-3 font-medium">Sent</th>
                    <th className="px-4 py-3 font-medium">Agent</th>
                    <th className="px-4 py-3 font-medium">Status</th>
                    <th className="px-4 py-3 font-medium">Reply</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {logs.map(log => (
                    <tr key={log.id}>
                      <td className="whitespace-nowrap px-4 py-3 text-heading/60">
                        {formatDateTime(log.createdAt)}
                      </td>
                      <td className="px-4 py-3 font-medium text-heading">
                        {agentLabel(log.target)}
                        <span className="block text-xs font-normal text-heading/50">{log.hospitalId}</span>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={log.status} />
                      </td>
                      <td className="px-4 py-3 text-heading/60">{log.replyMessage ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </section>
  )
}

export default PingPanel
