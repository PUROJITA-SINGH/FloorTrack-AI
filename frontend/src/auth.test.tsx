/// <reference types="@testing-library/jest-dom/vitest" />
import axios from 'axios'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import AccessToken from './components/AccessToken'
import AlertQueue from './components/AlertQueue'
import AssetDetailDrawer from './components/AssetDetailDrawer'
import Layout from './components/Layout'
import MapPage from './pages/MapPage'

vi.mock('axios', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const never = () => new Promise<never>(() => {})
const refusal = { response: { status: 401 } }
const serverError = { response: { status: 500 } }

const enterToken = (value: string) => {
  fireEvent.change(screen.getByLabelText('Access token for changes'), {
    target: { value },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Use token' }))
}

const sentHeaders = () =>
  vi.mocked(axios.post).mock.calls.map((call) => call[2]?.headers)

beforeEach(() => {
  vi.resetAllMocks()
  window.sessionStorage.clear()
})

describe('AccessToken', () => {
  it('is offered in the page header', () => {
    render(
      <MemoryRouter>
        <Layout />
      </MemoryRouter>,
    )

    expect(screen.getByLabelText('Access token for changes')).toHaveAttribute(
      'type',
      'password',
    )
  })

  it('keeps the token for this tab without showing it, until forgotten', () => {
    const { unmount } = render(<AccessToken />)
    enterToken('  secret-token  ')

    expect(window.sessionStorage.getItem('floortrack.accessToken')).toBe(
      'secret-token',
    )
    expect(window.localStorage).toHaveLength(0)
    expect(document.body.innerHTML).not.toContain('secret-token')

    unmount()
    render(<AccessToken />)
    fireEvent.click(screen.getByRole('button', { name: 'Forget token' }))

    expect(window.sessionStorage).toHaveLength(0)
    expect(screen.getByLabelText('Access token for changes')).toHaveValue('')
  })

  it.each(['two words', 'töken'])('does not accept %j', (value) => {
    render(<AccessToken />)
    enterToken(value)

    expect(screen.getByRole('alert')).toHaveTextContent('no spaces')
    expect(window.sessionStorage).toHaveLength(0)
  })
})

describe('confirming a status', () => {
  const asset = {
    id: '00000000-0000-0000-0000-000000000001',
    code: 'P-001',
    zone: 'Ward A',
    confidence_band: 'high',
    operational_status: 'status_unknown',
    status_confirmed_at: null,
  }

  const renderDrawer = async (onClose = vi.fn()) => {
    // The panel's own details load; the other requests stay pending.
    vi.mocked(axios.get).mockImplementation((url: string) =>
      url === `/api/assets/${asset.id}`
        ? Promise.resolve({ data: null })
        : never(),
    )
    render(
      <>
        <AccessToken />
        <AssetDetailDrawer asset={asset} onClose={onClose} />
      </>,
    )
    await screen.findByRole('button', { name: 'Confirm available' })
    return onClose
  }

  const confirm = () =>
    fireEvent.click(screen.getByRole('button', { name: 'Confirm available' }))

  it('sends the entered token', async () => {
    vi.mocked(axios.post).mockImplementation(never)
    await renderDrawer()
    enterToken('secret-token')
    confirm()

    expect(sentHeaders()).toEqual([{ Authorization: 'Bearer secret-token' }])
  })

  it('says that the token is the problem when refused', async () => {
    vi.mocked(axios.post).mockRejectedValue(refusal)
    await renderDrawer()
    confirm()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'access token is missing or wrong',
    )
    expect(sentHeaders()).toEqual([{}])
  })

  it('does not blame the token for other failures', async () => {
    vi.mocked(axios.post).mockRejectedValue(serverError)
    await renderDrawer()
    confirm()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Could not confirm status',
    )
  })

  it('stays open while the token is entered', async () => {
    const onClose = await renderDrawer()

    fireEvent.pointerDown(screen.getByLabelText('Access token for changes'))
    expect(onClose).not.toHaveBeenCalled()

    fireEvent.pointerDown(document.body)
    expect(onClose).toHaveBeenCalled()
  })
})

describe('alert actions', () => {
  const alert = {
    id: 'alert-1',
    severity: 'medium',
    title: 'PAR deficit',
    message: 'Usable count (1) is below PAR (5).',
    zone_name: 'Ward A',
    created_at: '2026-11-29T06:00:00Z',
    status: 'open',
  }

  const renderQueue = async () => {
    vi.mocked(axios.get).mockResolvedValue({ data: [alert] })
    render(<AlertQueue />)
    await screen.findByText('PAR deficit')
  }

  it.each(['Acknowledge', 'Dismiss'])('%s sends the token', async (label) => {
    window.sessionStorage.setItem('floortrack.accessToken', 'secret-token')
    vi.mocked(axios.post).mockResolvedValue({ data: {} })
    await renderQueue()
    fireEvent.click(screen.getByRole('button', { name: label }))

    expect(
      await screen.findByText(/No open alerts/),
    ).toBeInTheDocument()
    expect(sentHeaders()).toEqual([{ Authorization: 'Bearer secret-token' }])
  })

  it.each(['Acknowledge', 'Dismiss'])(
    'a refused %s keeps the alert and names the token',
    async (label) => {
      vi.mocked(axios.post).mockRejectedValue(refusal)
      await renderQueue()
      fireEvent.click(screen.getByRole('button', { name: label }))

      expect(await screen.findByRole('alert')).toHaveTextContent(
        'access token is missing or wrong',
      )
      expect(screen.getByText('PAR deficit')).toBeInTheDocument()
      expect(screen.queryByText(/Could not load alerts/)).toBeNull()
    },
  )

  it('reports another failure without calling it a loading failure', async () => {
    vi.mocked(axios.post).mockRejectedValue(serverError)
    await renderQueue()
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Could not update the alert',
    )
    expect(screen.getByText('PAR deficit')).toBeInTheDocument()
  })
})

describe('running fusion', () => {
  const runFusion = async () => {
    vi.mocked(axios.get).mockImplementation((url: string) =>
      url === '/api/zones' || url === '/api/assets'
        ? Promise.resolve({ data: [] })
        : never(),
    )
    render(<MapPage />)
    await screen.findByText(/No assets found/)
    // A refused request settles at once, so its state updates must be inside act.
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Run fusion' }))
    })
  }

  it('sends the token', async () => {
    window.sessionStorage.setItem('floortrack.accessToken', 'secret-token')
    vi.mocked(axios.post).mockImplementation(never)
    await runFusion()

    expect(sentHeaders()).toEqual([{ Authorization: 'Bearer secret-token' }])
  })

  it('says that the token is the problem when refused', async () => {
    vi.mocked(axios.post).mockRejectedValue(refusal)
    await runFusion()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'access token is missing or wrong',
    )
  })
})

describe('every change goes through the token helper', () => {
  it('has no other write call in the application', () => {
    const sources = import.meta.glob<string>(
      ['./**/*.{ts,tsx}', '!./**/*.test.{ts,tsx}'],
      { query: '?raw', import: 'default', eager: true },
    )
    const writers = Object.entries(sources)
      .filter(([, source]) =>
        /axios\s*\.\s*(post|put|patch|delete|request)\b|\bfetch\(|axios\(/.test(
          source,
        ),
      )
      .map(([path]) => path)

    expect(Object.keys(sources).length).toBeGreaterThan(10)
    expect(writers).toEqual(['./auth.ts'])
  })
})
