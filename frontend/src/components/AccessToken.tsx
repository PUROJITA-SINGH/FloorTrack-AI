import { useState, type FormEvent } from 'react'
import { readAccessToken, saveAccessToken } from '../auth'

// Visible ASCII without spaces, which is what the backend accepts.
const TOKEN_PATTERN = /^[!-~]+$/

function AccessToken() {
  const [entered, setEntered] = useState(() => readAccessToken() !== '')
  const [draft, setDraft] = useState('')
  const [invalid, setInvalid] = useState(false)

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const token = draft.trim()
    if (!token) return
    if (!TOKEN_PATTERN.test(token)) {
      setInvalid(true)
      return
    }
    saveAccessToken(token)
    setDraft('')
    setInvalid(false)
    setEntered(true)
  }

  const forget = () => {
    saveAccessToken('')
    setEntered(false)
  }

  // Using this control must not close an open asset panel.
  return (
    <div data-keeps-panel-open style={wrapperStyle}>
      {entered ? (
        <>
          <span>Access token entered. It is checked when you make a change.</span>
          <button type="button" onClick={forget} style={buttonStyle}>
            Forget token
          </button>
        </>
      ) : (
        <form onSubmit={submit} style={wrapperStyle}>
          {invalid && (
            <span role="alert" style={{ color: 'var(--status-conflict)' }}>
              A token has no spaces and only plain keyboard characters.
            </span>
          )}
          <label htmlFor="access-token">Access token for changes</label>
          <input
            id="access-token"
            type="password"
            autoComplete="off"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            style={inputStyle}
          />
          <button type="submit" style={buttonStyle}>
            Use token
          </button>
        </form>
      )}
    </div>
  )
}

const wrapperStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: 8,
  color: 'var(--text-2)',
  fontSize: 13,
} as const

const inputStyle = {
  width: 180,
  minHeight: 36,
  padding: '0 8px',
  border: '1px solid var(--border)',
  borderRadius: 'var(--radius-sm)',
  fontFamily: 'var(--font-mono)',
  fontSize: 13,
} as const

const buttonStyle = {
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

export default AccessToken
