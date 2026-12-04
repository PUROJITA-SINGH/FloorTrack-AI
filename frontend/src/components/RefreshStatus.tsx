import { REFRESH_SECONDS } from '../polling'

type Props = {
  updatedAt: Date | null
  failed: boolean
  // For a part of a page whose page already states the interval.
  failureOnly?: boolean
}

// States how often the page refreshes, and when a refresh has failed, that the
// data on screen is older than that.
function RefreshStatus({ updatedAt, failed, failureOnly = false }: Props) {
  return (
    <div style={style}>
      {!failureOnly && (
        <span>
          {updatedAt ? `Updated ${updatedAt.toLocaleTimeString()}. ` : ''}
          Refreshes every {REFRESH_SECONDS} seconds.
        </span>
      )}
      {failed && updatedAt && (
        <p role="status" style={warningStyle}>
          The latest refresh failed; showing the data from{' '}
          {updatedAt.toLocaleTimeString()}. Trying again.
        </p>
      )}
    </div>
  )
}

const style = {
  color: 'var(--text-3)',
  fontFamily: 'var(--font-mono)',
  fontSize: 12,
} as const

const warningStyle = {
  margin: '4px 0 0',
  color: 'var(--status-warn)',
  fontFamily: 'var(--font-sans)',
  fontSize: 13,
} as const

export default RefreshStatus
