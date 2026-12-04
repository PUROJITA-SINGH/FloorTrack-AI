import axios from 'axios'
import { useEffect, useRef, useState } from 'react'
import { changeErrorMessage, postChange } from '../auth'
import { REFRESH_INTERVAL_MS, readOptions } from '../polling'
import RefreshStatus from './RefreshStatus'

type AlertItem = {
  id: string
  severity: string
  title: string
  message: string
  zone_name: string
  created_at: string
  status: string
}

type Props = {
  // Given by a page that brings the alerts up to date itself (the inventory
  // page): the list is requested again whenever this value changes, and the
  // queue keeps no timer of its own. Without it the queue polls on its own.
  refreshWith?: number
}

function AlertQueue({ refreshWith }: Props) {
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)
  const [refreshFailed, setRefreshFailed] = useState(false)
  // Counts completed changes, so a list requested before one is not shown after.
  const changes = useRef(0)
  const busy = useRef(false)
  const loaded = useRef(false)
  const pagePolls = refreshWith !== undefined
  const [busyAlertId, setBusyAlertId] = useState<string | null>(null)
  const [changeError, setChangeError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const fetchAlerts = async () => {
      if (busy.current) return
      busy.current = true
      const changesBefore = changes.current
      try {
        const { data } = await axios.get<AlertItem[]>('/api/alerts', {
          params: { status: 'open' },
          ...readOptions(controller.signal),
        })
        // An unexpected body must not look like "no alerts".
        if (!Array.isArray(data)) throw new Error('Unexpected response')
        if (controller.signal.aborted) return
        // An alert dismissed meanwhile would come back, so this list is dropped.
        if (changes.current === changesBefore) setAlerts(data)
        loaded.current = true
        setUpdatedAt(new Date())
        setError(false)
        setRefreshFailed(false)
      } catch {
        if (controller.signal.aborted) return
        // A failed refresh keeps the list; only a queue that never loaded fails.
        setRefreshFailed(true)
        if (!loaded.current) setError(true)
      } finally {
        busy.current = false
        if (!controller.signal.aborted) setLoading(false)
      }
    }

    void fetchAlerts()
    const intervalId = pagePolls
      ? null
      : window.setInterval(() => void fetchAlerts(), REFRESH_INTERVAL_MS)
    return () => {
      controller.abort()
      busy.current = false
      if (intervalId !== null) window.clearInterval(intervalId)
    }
  }, [refreshWith, pagePolls])

  const changeAlert = async (
    alertId: string,
    action: 'acknowledge' | 'dismiss',
    body?: { actor: string },
  ) => {
    setBusyAlertId(alertId)
    setChangeError('')
    try {
      await postChange(
        `/api/alerts/${encodeURIComponent(alertId)}/${action}`,
        body,
      )
      changes.current += 1
      setAlerts((current) => current.filter((alert) => alert.id !== alertId))
    } catch (error) {
      // The list is still correct, so it stays on screen.
      setChangeError(
        changeErrorMessage(error, 'Could not update the alert. Try again.'),
      )
    } finally {
      setBusyAlertId(null)
    }
  }

  const acknowledge = (alertId: string) =>
    changeAlert(alertId, 'acknowledge', { actor: 'demo_admin' })

  const dismiss = (alertId: string) => changeAlert(alertId, 'dismiss')

  return (
    <section aria-label="Open alerts">
      <h2 style={headingStyle}>Open alerts</h2>
      <RefreshStatus
        updatedAt={updatedAt}
        failed={refreshFailed}
        failureOnly={pagePolls}
      />
      {loading && (
        <div role="status" aria-label="Loading alerts" style={listStyle}>
          {Array.from({ length: 3 }, (_, index) => (
            <div key={index} style={skeletonCardStyle}>
              <span style={skeletonLineStyle} />
              <span style={{ ...skeletonLineStyle, width: '80%' }} />
              <span style={{ ...skeletonLineStyle, width: '45%' }} />
            </div>
          ))}
        </div>
      )}
      {!loading && error && (
        <p role="alert" style={messageStyle}>
          Could not load alerts. Check connection and try again.
        </p>
      )}
      {changeError && (
        <p role="alert" style={{ ...messageStyle, marginBottom: 12 }}>
          {changeError}
        </p>
      )}
      {!loading && !error && alerts.length === 0 && (
        <p style={messageStyle}>
          No open alerts. Acknowledged and dismissed alerts are not listed, so
          check the table for current deficits.
        </p>
      )}
      {!loading && !error && alerts.length > 0 && (
        <div style={listStyle}>
          {alerts.map((alert) => {
            const severity = alert.severity.toLowerCase()
            const severityColor =
              severity === 'high'
                ? 'var(--status-conflict)'
                : severity === 'medium'
                  ? 'var(--status-warn)'
                  : 'var(--text-3)'
            return (
              <article
                key={alert.id}
                style={{
                  ...cardStyle,
                  borderLeft: `4px solid ${severityColor}`,
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'flex-start',
                    gap: 12,
                  }}
                >
                  <h3 style={titleStyle}>{alert.title}</h3>
                  <span
                    style={{
                      ...badgeStyle,
                      color: severityColor,
                    }}
                  >
                    {severity.toUpperCase()}
                  </span>
                </div>
                <p style={bodyStyle}>{alert.message}</p>
                <div style={metadataStyle}>
                  <span>{alert.zone_name}</span>
                  <time
                    dateTime={alert.created_at}
                    style={{ fontFamily: 'var(--font-mono)' }}
                  >
                    {formatTimestamp(alert.created_at)}
                  </time>
                </div>
                <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
                  <button
                    type="button"
                    disabled={busyAlertId === alert.id}
                    onClick={() => void acknowledge(alert.id)}
                    style={acknowledgeButtonStyle}
                  >
                    {busyAlertId === alert.id ? 'Acknowledging…' : 'Acknowledge'}
                  </button>
                  <button
                    type="button"
                    disabled={busyAlertId === alert.id}
                    onClick={() => void dismiss(alert.id)}
                    style={dismissButtonStyle}
                  >
                    {busyAlertId === alert.id ? 'Updating…' : 'Dismiss'}
                  </button>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}

function formatTimestamp(value: string): string {
  const timestamp = Date.parse(value)
  return Number.isFinite(timestamp) ? new Date(timestamp).toLocaleString() : 'Unknown time'
}

const headingStyle = {
  margin: '0 0 12px',
  color: 'var(--text-1)',
  fontSize: 'var(--font-size-section-heading)',
  fontWeight: 600,
} as const

const listStyle = {
  display: 'grid',
  gap: 12,
} as const

const cardStyle = {
  padding: 14,
  border: '1px solid var(--border)',
  borderRadius: 'var(--radius-md)',
  background: 'var(--surface-1)',
} as const

const titleStyle = {
  margin: 0,
  color: 'var(--text-1)',
  fontSize: 15,
  fontWeight: 500,
} as const

const badgeStyle = {
  flex: '0 0 auto',
  fontSize: 12,
  fontWeight: 600,
} as const

const bodyStyle = {
  margin: '8px 0',
  color: 'var(--text-2)',
  fontSize: 13,
} as const

const metadataStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  gap: 8,
  color: 'var(--text-3)',
  fontSize: 12,
} as const

const acknowledgeButtonStyle = {
  minHeight: 44,
  padding: '0 12px',
  border: '1px solid var(--accent)',
  borderRadius: 'var(--radius-sm)',
  background: 'transparent',
  color: 'var(--accent)',
  fontFamily: 'var(--font-sans)',
  fontSize: 13,
  fontWeight: 500,
  cursor: 'pointer',
} as const

const dismissButtonStyle = {
  minHeight: 44,
  padding: '0 12px',
  border: 0,
  background: 'transparent',
  color: 'var(--text-2)',
  fontFamily: 'var(--font-sans)',
  fontSize: 13,
  cursor: 'pointer',
} as const

const messageStyle = {
  margin: 0,
  padding: 16,
  border: '1px solid var(--border)',
  borderRadius: 'var(--radius-md)',
  background: 'var(--surface-1)',
  color: 'var(--text-2)',
  fontSize: 14,
} as const

const skeletonCardStyle = {
  display: 'grid',
  gap: 10,
  padding: 16,
  border: '1px solid var(--border)',
  borderRadius: 'var(--radius-md)',
  background: 'var(--surface-1)',
} as const

const skeletonLineStyle = {
  display: 'block',
  width: '60%',
  height: 14,
  borderRadius: 'var(--radius-sm)',
  background: 'var(--surface-2)',
} as const

export default AlertQueue
