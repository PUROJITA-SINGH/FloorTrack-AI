// Prototype-level shared token. It is typed in by the user and kept for this
// browser tab only; it is never built into the application.
import axios from 'axios'

const STORAGE_KEY = 'floortrack.accessToken'

export function readAccessToken(): string {
  return window.sessionStorage.getItem(STORAGE_KEY) ?? ''
}

export function saveAccessToken(token: string): void {
  if (token) window.sessionStorage.setItem(STORAGE_KEY, token)
  else window.sessionStorage.removeItem(STORAGE_KEY)
}

// A request that changes data. The backend refuses it without the token.
export function postChange(url: string, body?: unknown) {
  const token = readAccessToken()
  return axios.post(url, body, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
}

export function changeErrorMessage(error: unknown, fallback: string): string {
  const status = (error as { response?: { status?: number } } | null)?.response
    ?.status
  return status === 401
    ? 'Change refused: the access token is missing or wrong. Enter it at the top of the page.'
    : fallback
}
