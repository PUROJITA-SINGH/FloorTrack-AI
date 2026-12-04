import axios from 'axios'
import AlertQueue from '../components/AlertQueue'
import RefreshStatus from '../components/RefreshStatus'
import { readOptions, usePolled } from '../polling'

type InventoryRow = {
  zone_name: string
  asset_type_name: string
  usable_count: number
  in_use_count: number
  maintenance_count: number
  status_unknown_count: number
  par_count: number
  deficit_count: number
  surplus_count: number
}

type Transfer = {
  source_zone: string
  destination_zone: string
  asset_id: string
  asset_code: string
  asset_type: string
}

const countColumns = [
  ['usable_count', 'Usable'],
  ['in_use_count', 'In use'],
  ['maintenance_count', 'Maintenance'],
  ['status_unknown_count', 'Status unknown'],
  ['par_count', 'PAR'],
] as const

const headings = [
  'Zone',
  'Asset type',
  ...countColumns.map(([, heading]) => heading),
  'Balance',
]

function balance(row: InventoryRow) {
  if (row.deficit_count > 0) {
    return { text: `Deficit of ${row.deficit_count}`, color: 'var(--status-conflict)' }
  }
  if (row.surplus_count > 0) {
    return { text: `Surplus of ${row.surplus_count}`, color: 'var(--accent)' }
  }
  return { text: 'At PAR', color: 'var(--status-usable)' }
}

// A total can look sufficient while one zone is short, so it is judged by zone.
function overallBalance(rows: InventoryRow[]) {
  const deficit = rows.some((row) => row.deficit_count > 0)
  const surplus = rows.some((row) => row.surplus_count > 0)
  if (deficit && surplus) return { text: 'Imbalance', color: 'var(--status-warn)' }
  if (deficit) return { text: 'Deficit', color: 'var(--status-conflict)' }
  if (surplus) return { text: 'Surplus', color: 'var(--accent)' }
  return { text: 'At PAR', color: 'var(--status-usable)' }
}

// An unexpected body must not look like an empty result.
function expectList<T>(data: unknown): T[] {
  if (!Array.isArray(data)) throw new Error('Unexpected response')
  return data as T[]
}

const loadInventory = async (signal: AbortSignal) =>
  expectList<InventoryRow>(
    (await axios.get<InventoryRow[]>('/api/inventory', readOptions(signal))).data,
  )

const loadTransfers = async (signal: AbortSignal) =>
  expectList<Transfer>(
    (
      await axios.get<Transfer[]>(
        '/api/inventory/recommendations',
        readOptions(signal),
      )
    ).data,
  )

function InventoryPage() {
  const inventory = usePolled(loadInventory)
  const recommended = usePolled(loadTransfers)
  const rows = inventory.data ?? []
  const loading = inventory.loading
  // A failed refresh keeps the table; only a page that never loaded is an error.
  const error = inventory.failed && inventory.data === null
  const transfers = recommended.data
  const transfersError = recommended.failed && transfers === null

  const total = (field: (typeof countColumns)[number][0]) =>
    rows.reduce((sum, row) => sum + row[field], 0)
  const unitsInDeficit = rows.reduce((sum, row) => sum + row.deficit_count, 0)
  const overall = overallBalance(rows)

  return (
    <section>
      <h1 style={titleStyle}>Inventory</h1>
      <RefreshStatus updatedAt={inventory.updatedAt} failed={inventory.failed} />
      {error && (
        <div role="alert" style={stateMessageStyle}>
          <p style={{ margin: '0 0 12px' }}>
            Could not load inventory. Check connection and try again.
          </p>
          <button type="button" onClick={inventory.retry} style={retryStyle}>
            Retry
          </button>
        </div>
      )}
      {!error && !loading && rows.length === 0 && (
        <p style={stateMessageStyle}>
          No inventory data. Seed the database and confirm asset statuses.
        </p>
      )}
      {loading && (
        <div
          role="status"
          aria-label="Loading inventory"
          style={tableShellStyle}
        >
          <table style={tableStyle}>
            <thead>
              <tr>
                {headings.map((heading) => (
                  <th key={heading} style={headerCellStyle}>{heading}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: 5 }, (_, index) => (
                <tr key={index} aria-hidden="true">
                  <td colSpan={headings.length} style={skeletonCellStyle}>
                    <span style={skeletonBarStyle} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!loading && !error && rows.length > 0 && (
        <>
          <div style={tableShellStyle}>
            <table style={tableStyle}>
              <thead>
                <tr>
                  {headings.map((heading) => (
                    <th key={heading} scope="col" style={headerCellStyle}>
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const { text, color } = balance(row)
                  return (
                    <tr
                      key={`${row.zone_name}-${row.asset_type_name}`}
                      style={{
                        background:
                          row.deficit_count > 0
                            ? 'var(--accent-subtle)'
                            : 'var(--surface-1)',
                      }}
                    >
                      <td style={cellStyle}>{row.zone_name}</td>
                      <td style={cellStyle}>{row.asset_type_name}</td>
                      {countColumns.map(([field]) => (
                        <td key={field} style={cellStyle}>{row[field]}</td>
                      ))}
                      <td style={{ ...cellStyle, color, ...balanceStyle }}>
                        {text}
                      </td>
                    </tr>
                  )
                })}
                <tr style={{ background: 'var(--surface-2)', fontWeight: 600 }}>
                  <td colSpan={2} style={cellStyle}>Total</td>
                  {countColumns.map(([field]) => (
                    <td key={field} style={cellStyle}>{total(field)}</td>
                  ))}
                  <td style={{ ...cellStyle, color: overall.color, ...balanceStyle }}>
                    {overall.text}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <p style={unconfirmedNoteStyle}>
            Only assets with a current availability confirmation count as
            usable, so no other asset counts toward a surplus. Zones without a
            PAR level are not listed.
          </p>

          <section aria-labelledby="transfers-heading" style={{ marginTop: 24 }}>
            <h2 id="transfers-heading" style={subheadingStyle}>
              Recommended transfers
            </h2>
            {transfersError ? (
              <p role="alert" style={stateMessageStyle}>
                Could not load recommended transfers. They are requested again
                every 10 seconds.
              </p>
            ) : transfers === null ? (
              <p role="status" style={stateMessageStyle}>
                Loading recommended transfers…
              </p>
            ) : transfers.length === 0 ? (
              <p style={stateMessageStyle}>
                {unitsInDeficit === 0
                  ? 'No recommended transfers: no zone has a deficit.'
                  : 'No recommended transfers: no zone has a surplus of the asset type that is needed. The deficits above remain.'}
              </p>
            ) : (
              <div style={recommendationStyle}>
                <p style={{ margin: '0 0 8px' }}>
                  Drafts only. Nothing is moved automatically; a person decides
                  whether to act. These drafts cover {transfers.length} of{' '}
                  {unitsInDeficit} units in deficit.
                </p>
                <ul style={{ margin: 0, paddingLeft: 20 }}>
                  {transfers.map((transfer) => (
                    <li key={transfer.asset_id} style={{ padding: '4px 0' }}>
                      <strong>{transfer.asset_code}</strong> (
                      {transfer.asset_type}): {transfer.source_zone} to{' '}
                      {transfer.destination_zone} · Draft
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>
        </>
      )}
      {/* Loading the inventory brings alerts up to date, so they load after it,
          and again after each refresh of it. */}
      {!loading && (
        <div style={{ marginTop: 24 }}>
          <AlertQueue refreshWith={inventory.updatedAt?.getTime() ?? 0} />
        </div>
      )}
    </section>
  )
}

const titleStyle = {
  margin: '0 0 16px',
  color: 'var(--text-1)',
  fontSize: 'var(--font-size-page-title)',
  lineHeight: 1.3,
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
  background: 'var(--surface-1)',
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
} as const

const skeletonCellStyle = {
  height: 52,
  padding: '12px 16px',
  borderBottom: '1px solid var(--border)',
} as const

const skeletonBarStyle = {
  display: 'block',
  width: '65%',
  height: 14,
  borderRadius: 'var(--radius-sm)',
  background: 'var(--surface-2)',
  opacity: 0.75,
} as const

const retryStyle = {
  minHeight: 44,
  padding: '0 14px',
  border: '1px solid var(--accent)',
  borderRadius: 'var(--radius-sm)',
  background: 'var(--accent)',
  color: 'var(--surface-1)',
  cursor: 'pointer',
} as const

const stateMessageStyle = {
  margin: 0,
  padding: 16,
  border: '1px solid var(--border)',
  borderRadius: 'var(--radius-md)',
  background: 'var(--surface-1)',
  color: 'var(--text-2)',
} as const

const balanceStyle = {
  fontWeight: 600,
  whiteSpace: 'nowrap',
} as const

const subheadingStyle = {
  margin: '0 0 12px',
  color: 'var(--text-1)',
  fontSize: 'var(--font-size-section-heading)',
  fontWeight: 600,
} as const

const unconfirmedNoteStyle = {
  margin: '12px 0 0',
  color: 'var(--text-3)',
  opacity: 0.8,
  fontSize: 13,
} as const

const recommendationStyle = {
  padding: 16,
  border: '1px solid var(--border)',
  borderRadius: 'var(--radius-md)',
  background: 'var(--surface-1)',
  color: 'var(--text-2)',
  fontSize: 14,
} as const

export default InventoryPage
