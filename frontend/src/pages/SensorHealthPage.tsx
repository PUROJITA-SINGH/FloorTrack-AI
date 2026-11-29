import axios from 'axios'
import { CircleCheck, CircleOff, RefreshCw, TriangleAlert } from 'lucide-react'
import { useEffect, useState } from 'react'

type HeartbeatStatus = 'active' | 'degraded' | 'offline'

type Sensor = {
  id: string
  type: 'camera' | 'gateway'
  name: string
  heartbeat_status: HeartbeatStatus
  last_heartbeat_at: string | null
  heartbeat_timeout_s: number
  last_detection_at: string | null
  coverage_zone_ids: string[]
}

type Snapshot = { sensors: Sensor[]; checkedAt: Date }

const statusDisplay = {
  active: { label: 'Active', Icon: CircleCheck, color: 'var(--status-usable)' },
  degraded: { label: 'Degraded', Icon: TriangleAlert, color: 'var(--status-warn)' },
  offline: { label: 'Offline', Icon: CircleOff, color: 'var(--status-conflict)' },
} as const

const REQUEST_TIMEOUT_MS = 10000

function statusDetail(sensor: Sensor): string {
  if (sensor.heartbeat_status === 'active') return 'Heartbeat is on time'
  if (sensor.heartbeat_status === 'degraded') return 'Heartbeat is late'
  return sensor.last_heartbeat_at
    ? 'Heartbeats have stopped'
    : 'No heartbeat received yet'
}

function formatAge(from: string, to: Date): string {
  const seconds = Math.max(0, Math.floor((to.getTime() - Date.parse(from)) / 1000))
  if (seconds < 60) return `${seconds} s ago`
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} h ago`
  return `${Math.floor(seconds / 86400)} d ago`
}

function Timestamp({
  value,
  checkedAt,
  emptyText,
}: {
  value: string | null
  checkedAt: Date
  emptyText: string
}) {
  if (!value) return <span style={mutedStyle}>{emptyText}</span>
  return (
    <>
      <time dateTime={value} style={{ whiteSpace: 'nowrap' }}>
        {new Date(value).toLocaleString()}
      </time>
      <div style={detailStyle}>{formatAge(value, checkedAt)}</div>
    </>
  )
}

function coverageText(
  sensor: Sensor,
  zoneNames: Map<string, string> | null,
): string {
  if (sensor.type === 'gateway') return 'Not zone-based'
  const ids = sensor.coverage_zone_ids
  if (ids.length === 0) return 'No coverage zones configured'
  if (!zoneNames) {
    return `${ids.length} zone${ids.length === 1 ? '' : 's'} (names unavailable)`
  }
  return ids.map((id) => zoneNames.get(id) ?? 'Unknown zone').join(', ')
}

function outageSummary(sensors: Sensor[]): string | null {
  const count = (status: HeartbeatStatus) =>
    sensors.filter((sensor) => sensor.heartbeat_status === status).length
  const parts = (['offline', 'degraded'] as const)
    .filter((status) => count(status) > 0)
    .map((status) => `${count(status)} ${status}`)
  if (parts.length === 0) return null
  return `Devices: ${parts.join(', ')}. Coverage may be reduced. Asset locations, confidence bands and operational status are not changed by a device outage.`
}

function SensorHealthPage() {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null)
  const [zoneNames, setZoneNames] = useState<Map<string, string> | null>(null)
  const [loading, setLoading] = useState(true)
  const [failed, setFailed] = useState(false)
  const [requestNumber, setRequestNumber] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const options = { signal: controller.signal, timeout: REQUEST_TIMEOUT_MS }

    axios
      .get<{ sensors: Sensor[] }>('/api/v1/sensors', options)
      .then(({ data }) => {
        if (controller.signal.aborted) return
        // An unexpected body must not look like "no sensors".
        if (!Array.isArray(data?.sensors)) throw new Error('Unexpected response')
        setSnapshot({ sensors: data.sensors, checkedAt: new Date() })
        setFailed(false)
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true)
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })

    // Zone names only label the coverage column; the page works without them.
    axios
      .get<{ id: string; name: string }[]>('/api/zones', options)
      .then(({ data }) => {
        if (controller.signal.aborted || !Array.isArray(data)) return
        setZoneNames(new Map(data.map((zone) => [zone.id, zone.name])))
      })
      .catch(() => {})

    return () => controller.abort()
  }, [requestNumber])

  const refresh = () => {
    setLoading(true)
    setRequestNumber((number) => number + 1)
  }

  const summary = snapshot ? outageSummary(snapshot.sensors) : null

  return (
    <section>
      <h1 style={titleStyle}>Sensor Health</h1>
      <p style={introStyle}>
        Heartbeat status shows whether a device is reporting in. Last detection
        shows when it last produced a sensor event. A quiet device with an
        on-time heartbeat is healthy, and a recent detection does not make a
        late heartbeat current.
      </p>

      <div style={toolbarStyle}>
        <button type="button" onClick={refresh} disabled={loading} style={buttonStyle}>
          <RefreshCw size={16} aria-hidden="true" />
          Refresh
        </button>
        {snapshot && (
          <span style={mutedStyle}>
            Checked at {snapshot.checkedAt.toLocaleTimeString()}. This page does
            not update on its own.
          </span>
        )}
      </div>

      {loading && (
        <p role="status" style={messageStyle}>
          Loading sensor health…
        </p>
      )}
      {!loading && failed && (
        <p role="alert" style={{ ...messageStyle, borderColor: 'var(--status-conflict)' }}>
          {snapshot
            ? `Could not refresh sensor health. The values below were checked at ${snapshot.checkedAt.toLocaleTimeString()} and may be out of date.`
            : 'Could not load sensor health. Device status is unknown. Check the connection and select Refresh.'}
        </p>
      )}

      {snapshot && snapshot.sensors.length === 0 && (
        <p style={messageStyle}>
          No sensors are registered. Seed the database to add cameras and
          gateways.
        </p>
      )}

      {snapshot && snapshot.sensors.length > 0 && (
        <>
          {summary && (
            <p
              role="status"
              style={{ ...messageStyle, borderColor: 'var(--status-warn)' }}
            >
              {summary}
            </p>
          )}
          <div style={tableShellStyle}>
            <table style={tableStyle}>
              <thead>
                <tr>
                  {[
                    'Device',
                    'Heartbeat status',
                    'Last heartbeat',
                    'Timeout',
                    'Last detection',
                    'Coverage zones',
                  ].map((heading) => (
                    <th key={heading} scope="col" style={headerCellStyle}>
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {snapshot.sensors.map((sensor) => {
                  const { label, Icon, color } =
                    statusDisplay[sensor.heartbeat_status]
                  return (
                    <tr key={sensor.id}>
                      <th scope="row" style={cellStyle}>
                        {sensor.name}
                        <div style={detailStyle}>
                          {sensor.type === 'camera' ? 'Camera' : 'Gateway'}
                        </div>
                      </th>
                      <td style={cellStyle}>
                        <span style={{ ...statusStyle, color }}>
                          <Icon size={16} aria-hidden="true" />
                          {label}
                        </span>
                        <div style={detailStyle}>{statusDetail(sensor)}</div>
                      </td>
                      <td style={cellStyle}>
                        <Timestamp
                          value={sensor.last_heartbeat_at}
                          checkedAt={snapshot.checkedAt}
                          emptyText="Never received"
                        />
                      </td>
                      <td style={cellStyle}>{sensor.heartbeat_timeout_s} s</td>
                      <td style={cellStyle}>
                        <Timestamp
                          value={sensor.last_detection_at}
                          checkedAt={snapshot.checkedAt}
                          emptyText="No detections recorded"
                        />
                      </td>
                      <td style={cellStyle}>
                        {coverageText(sensor, zoneNames)}
                        {sensor.type === 'camera' &&
                          sensor.heartbeat_status !== 'active' && (
                            <div style={detailStyle}>Coverage may be reduced</div>
                          )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  )
}

const titleStyle = {
  margin: '0 0 12px',
  color: 'var(--text-1)',
  fontSize: 'var(--font-size-page-title)',
  lineHeight: 1.3,
} as const

const introStyle = {
  maxWidth: 680,
  margin: '0 0 16px',
  color: 'var(--text-2)',
} as const

const toolbarStyle = {
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'center',
  gap: 12,
  marginBottom: 16,
} as const

const buttonStyle = {
  minHeight: 44,
  display: 'inline-flex',
  alignItems: 'center',
  gap: 8,
  padding: '0 14px',
  border: 0,
  borderRadius: 'var(--radius-sm)',
  background: 'var(--accent)',
  color: 'var(--surface-1)',
  fontFamily: 'var(--font-sans)',
  fontSize: 13,
  fontWeight: 500,
  cursor: 'pointer',
} as const

const messageStyle = {
  margin: '0 0 16px',
  padding: 16,
  border: '1px solid var(--border)',
  borderRadius: 'var(--radius-md)',
  background: 'var(--surface-1)',
  color: 'var(--text-2)',
} as const

const tableShellStyle = {
  overflowX: 'auto',
  border: '1px solid var(--border)',
  borderRadius: 'var(--radius-md)',
  background: 'var(--surface-1)',
} as const

const tableStyle = {
  width: '100%',
  borderCollapse: 'collapse',
  textAlign: 'left',
} as const

const headerCellStyle = {
  padding: '12px 16px',
  borderBottom: '1px solid var(--border)',
  background: 'var(--surface-2)',
  color: 'var(--text-2)',
  fontSize: 13,
  fontWeight: 500,
  whiteSpace: 'nowrap',
} as const

const cellStyle = {
  padding: '12px 16px',
  borderBottom: '1px solid var(--border)',
  color: 'var(--text-1)',
  fontSize: 14,
  fontWeight: 400,
  verticalAlign: 'top',
} as const

const statusStyle = {
  display: 'inline-flex',
  alignItems: 'center',
  gap: 6,
  fontWeight: 600,
} as const

const detailStyle = {
  color: 'var(--text-3)',
  fontSize: 13,
} as const

const mutedStyle = {
  color: 'var(--text-3)',
  fontSize: 13,
} as const

export default SensorHealthPage
