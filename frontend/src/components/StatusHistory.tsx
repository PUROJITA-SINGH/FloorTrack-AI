import axios from 'axios'
import { useEffect, useState } from 'react'

type StatusHistoryEntry = {
  id: string
  status: string
  source: string
  actor: string | null
  reason: string
  adapter_name: string | null
  created_at: string
}

type StatusHistoryProps = {
  assetId: string
  /** Changes whenever the current status does, so the list is loaded again. */
  refreshKey: string
}

type LoadState = {
  key: string
  entries: StatusHistoryEntry[]
  failed: boolean
}

function label(value: string): string {
  const words = value.replace(/^status_/, '').replaceAll('_', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

// For updates made by a person the API stores the source name as the adapter
// name, which names no adapter.
function adapterOf(entry: StatusHistoryEntry): string | null {
  return entry.adapter_name === entry.source ? null : entry.adapter_name
}

function actorLines(entry: StatusHistoryEntry) {
  const adapter = adapterOf(entry)
  const actor = entry.actor === adapter ? null : entry.actor
  return (
    <>
      {adapter && <div>Adapter: {adapter}</div>}
      {actor && <div>Actor: {actor}</div>}
      {!adapter && !actor && <div>Actor: not recorded</div>}
    </>
  )
}

function StatusHistory({ assetId, refreshKey }: StatusHistoryProps) {
  const [state, setState] = useState<LoadState | null>(null)
  const [retry, setRetry] = useState(0)
  // A result only counts when it matches the request currently being shown.
  const key = `${assetId}|${refreshKey}|${retry}`
  const ready = state?.key === key

  useEffect(() => {
    const controller = new AbortController()

    axios
      .get<StatusHistoryEntry[]>(
        `/api/assets/${encodeURIComponent(assetId)}/status-history`,
        { signal: controller.signal },
      )
      .then(({ data }) => {
        if (controller.signal.aborted) return
        // An unexpected body must not look like "nothing was ever recorded".
        if (!Array.isArray(data)) throw new Error('Unexpected response')
        setState({ key, entries: data, failed: false })
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setState({ key, entries: [], failed: true })
        }
      })

    return () => controller.abort()
  }, [assetId, key])

  return (
    <section
      aria-labelledby="asset-status-history-heading"
      style={{ padding: 16, borderTop: '1px solid var(--border)' }}
    >
      <h2 style={headingStyle} id="asset-status-history-heading">
        Status history
      </h2>
      {!ready ? (
        <p style={metaStyle}>Loading status history…</p>
      ) : state.failed ? (
        <div role="alert">
          <p style={{ ...metaStyle, color: 'var(--status-conflict)' }}>
            Could not load status history.
          </p>
          <button
            type="button"
            onClick={() => setRetry((count) => count + 1)}
            style={buttonStyle}
          >
            Retry status history
          </button>
        </div>
      ) : state.entries.length === 0 ? (
        <p style={metaStyle}>No status changes recorded.</p>
      ) : (
        <>
          <p style={metaStyle}>
            Past records, newest first. An earlier entry does not mean the asset
            has that status now.
          </p>
          <ol style={{ margin: 0, paddingLeft: 20 }}>
            {state.entries.map((entry) => (
              <li key={entry.id} style={itemStyle}>
                <div style={{ color: 'var(--text-1)', fontWeight: 600 }}>
                  {label(entry.status)}
                </div>
                <div>
                  <time dateTime={entry.created_at}>
                    {new Date(entry.created_at).toLocaleString()}
                  </time>
                </div>
                <div>Source: {label(entry.source)}</div>
                {actorLines(entry)}
                <div style={{ overflowWrap: 'anywhere' }}>
                  Reason: {entry.reason}
                </div>
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  )
}

const headingStyle = {
  margin: '0 0 10px',
  color: 'var(--text-1)',
  fontSize: 'var(--font-size-section-heading)',
  lineHeight: 1.3,
  fontWeight: 600,
} as const

const metaStyle = {
  marginTop: 6,
  color: 'var(--text-3)',
  fontSize: 13,
} as const

const itemStyle = {
  padding: '6px 0',
  color: 'var(--text-2)',
  fontSize: 13,
} as const

const buttonStyle = {
  minHeight: 44,
  padding: '0 10px',
  border: '1px solid var(--border)',
  borderRadius: 'var(--radius-sm)',
  background: 'var(--surface-1)',
  color: 'var(--text-2)',
  fontFamily: 'var(--font-sans)',
  fontSize: 13,
  cursor: 'pointer',
} as const

export default StatusHistory
