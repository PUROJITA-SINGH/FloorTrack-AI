/// <reference types="@testing-library/jest-dom/vitest" />
// Gate C8: the map, inventory and alerts refresh by polling, every 10 seconds.
import axios from 'axios'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import AlertQueue from './components/AlertQueue'
import InventoryPage from './pages/InventoryPage'
import MapPage from './pages/MapPage'

vi.mock('axios', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const INTERVAL = 10_000

type Pending = { resolve: (value: unknown) => void; reject: (e: unknown) => void }

const row = (zone: string, usable: number) => ({
  zone_name: zone,
  asset_type_name: 'Infusion Pump',
  usable_count: usable,
  in_use_count: 0,
  maintenance_count: 0,
  status_unknown_count: 0,
  par_count: 5,
  deficit_count: 0,
  surplus_count: 0,
})

const alert = (id: string, title: string) => ({
  id,
  severity: 'medium',
  title,
  message: 'Usable count is below PAR.',
  zone_name: 'Ward A',
  created_at: '2026-12-04T06:00:00Z',
  status: 'open',
})

const asset = (code: string) => ({
  id: `id-${code}`,
  code,
  asset_type_id: 'type-1',
  current_zone_id: 'zone-1',
  confidence_band: 'high',
  decision_status: 'confirmed',
  operational_status: 'available',
  updated_at: `updated-${code}`,
})

const zone = {
  id: 'zone-1',
  name: 'Ward A',
  polygon_json: [
    [0, 0],
    [100, 0],
    [100, 100],
    [0, 100],
  ],
}

// Replies per URL, taken in order; the last one repeats.
function serve(replies: Record<string, unknown[]>) {
  const taken: Record<string, number> = {}
  vi.mocked(axios.get).mockImplementation((url: string) => {
    const list = replies[url] ?? [[]]
    const index = Math.min(taken[url] ?? 0, list.length - 1)
    taken[url] = (taken[url] ?? 0) + 1
    const reply = list[index]
    return reply instanceof Error
      ? Promise.reject(reply)
      : Promise.resolve({ data: reply })
  })
}

const urls = () => vi.mocked(axios.get).mock.calls.map(([url]) => url)
const count = (url: string) => urls().filter((u) => u === url).length

const settle = (ms = 0) =>
  act(async () => {
    await vi.advanceTimersByTimeAsync(ms)
  })

beforeEach(() => {
  vi.resetAllMocks()
  window.sessionStorage.clear()
  vi.useFakeTimers()
})

afterEach(() => {
  vi.useRealTimers()
})

describe('inventory page', () => {
  it('shows new counts within the stated interval', async () => {
    serve({ '/api/inventory': [[row('Ward A', 3)], [row('Ward A', 4)]] })
    render(<InventoryPage />)
    await settle()
    expect(screen.getAllByRole('cell', { name: '3' }).length).toBeGreaterThan(0)

    await settle(INTERVAL - 1)
    expect(count('/api/inventory')).toBe(1)
    expect(screen.queryByRole('cell', { name: '4' })).toBeNull()

    await settle(1)
    expect(count('/api/inventory')).toBe(2)
    expect(screen.getAllByRole('cell', { name: '4' }).length).toBeGreaterThan(0)
    expect(screen.queryByRole('cell', { name: '3' })).toBeNull()
  })

  it('refreshes the transfers too, and says how often it refreshes', async () => {
    serve({ '/api/inventory': [[row('Ward A', 3)]] })
    render(<InventoryPage />)
    await settle(INTERVAL)

    expect(count('/api/inventory/recommendations')).toBe(2)
    expect(document.body.textContent).toContain('Refreshes every 10 seconds')
  })

  it('refreshes the alerts after the inventory, which brings them up to date', async () => {
    serve({ '/api/inventory': [[row('Ward A', 3)]] })
    render(<InventoryPage />)
    await settle()
    await settle(INTERVAL)
    await settle(INTERVAL)

    const order = urls().filter((u) => u === '/api/inventory' || u === '/api/alerts')
    expect(order).toEqual([
      '/api/inventory',
      '/api/alerts',
      '/api/inventory',
      '/api/alerts',
      '/api/inventory',
      '/api/alerts',
    ])
  })

  it('does not ask for alerts while an inventory refresh is on its way', async () => {
    const waiting: Pending[] = []
    let inventoryCalls = 0
    vi.mocked(axios.get).mockImplementation((url: string) => {
      if (url !== '/api/inventory') return Promise.resolve({ data: [] })
      inventoryCalls += 1
      return inventoryCalls === 1
        ? Promise.resolve({ data: [row('Ward A', 3)] })
        : new Promise((resolve, reject) => waiting.push({ resolve, reject }))
    })
    render(<InventoryPage />)
    await settle()
    const alertsBefore = count('/api/alerts')

    await settle(INTERVAL * 2)
    expect(waiting).toHaveLength(1)
    expect(count('/api/alerts')).toBe(alertsBefore)

    await act(async () => {
      waiting[0].resolve({ data: [row('Ward A', 4)] })
    })
    expect(count('/api/alerts')).toBe(alertsBefore + 1)
  })

  it('keeps the table and says so when a refresh fails, then recovers', async () => {
    serve({
      '/api/inventory': [[row('Ward A', 3)], new Error('offline'), [row('Ward A', 6)]],
    })
    render(<InventoryPage />)
    await settle()

    await settle(INTERVAL)
    expect(screen.getAllByRole('cell', { name: '3' }).length).toBeGreaterThan(0)
    expect(screen.getByText(/latest refresh failed/i)).toBeInTheDocument()
    expect(screen.queryByText(/Could not load inventory/)).toBeNull()

    await settle(INTERVAL)
    expect(screen.getAllByRole('cell', { name: '6' }).length).toBeGreaterThan(0)
    expect(screen.queryByText(/latest refresh failed/i)).toBeNull()
  })

  it('stops asking once the page is left', async () => {
    serve({ '/api/inventory': [[row('Ward A', 3)]] })
    const { unmount } = render(<InventoryPage />)
    await settle()
    unmount()
    const before = vi.mocked(axios.get).mock.calls.length

    await settle(INTERVAL * 3)

    expect(vi.mocked(axios.get).mock.calls.length).toBe(before)
  })

  it('never waits for ever on a request that does not answer', async () => {
    serve({ '/api/inventory': [[row('Ward A', 3)]] })
    render(<InventoryPage />)
    await settle(INTERVAL)

    const calls = vi.mocked(axios.get).mock.calls
    expect(calls.length).toBeGreaterThan(2)
    for (const [url, options] of calls) {
      const timeout = (options as { timeout?: number } | undefined)?.timeout
      expect(timeout, String(url)).toBeGreaterThan(0)
      expect(timeout, String(url)).toBeLessThan(INTERVAL)
    }
  })

  it('offers a retry when the first load fails, and keeps trying', async () => {
    serve({ '/api/inventory': [new Error('offline'), new Error('offline'), [row('Ward A', 3)]] })
    render(<InventoryPage />)
    await settle()
    expect(screen.getByRole('alert')).toHaveTextContent('Could not load inventory')
    expect(screen.queryByRole('status', { name: 'Loading inventory' })).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    await settle()
    expect(count('/api/inventory')).toBe(2)
    expect(screen.getByRole('alert')).toHaveTextContent('Could not load inventory')

    await settle(INTERVAL)
    expect(screen.getAllByRole('cell', { name: '3' }).length).toBeGreaterThan(0)
    expect(screen.queryByText(/Could not load inventory/)).toBeNull()
  })

  it('does not stack requests while one is still waiting', async () => {
    const waiting: Pending[] = []
    vi.mocked(axios.get).mockImplementation((url: string) =>
      url === '/api/inventory'
        ? new Promise((resolve, reject) => waiting.push({ resolve, reject }))
        : Promise.resolve({ data: [] }),
    )
    render(<InventoryPage />)
    await settle(INTERVAL * 3)

    expect(waiting).toHaveLength(1)
  })
})

describe('alerts', () => {
  const renderQueue = async () => {
    render(<AlertQueue />)
    await settle()
  }

  it('shows a new alert within the stated interval', async () => {
    serve({ '/api/alerts': [[], [alert('a1', 'PAR deficit')]] })
    await renderQueue()
    expect(screen.getByText(/No open alerts/)).toBeInTheDocument()

    await settle(INTERVAL - 1)
    expect(screen.queryByText('PAR deficit')).toBeNull()
    await settle(1)

    expect(screen.getByText('PAR deficit')).toBeInTheDocument()
  })

  it('keeps the list, and says so, when a refresh fails', async () => {
    serve({ '/api/alerts': [[alert('a1', 'PAR deficit')], new Error('offline')] })
    await renderQueue()

    await settle(INTERVAL)

    expect(screen.getByText('PAR deficit')).toBeInTheDocument()
    expect(screen.getByText(/latest refresh failed/i)).toBeInTheDocument()
    expect(screen.queryByText(/Could not load alerts/)).toBeNull()
  })

  it('does not bring back an alert dismissed while a refresh was on its way', async () => {
    const late: Pending[] = []
    let calls = 0
    vi.mocked(axios.get).mockImplementation(() => {
      calls += 1
      return calls === 1
        ? Promise.resolve({ data: [alert('a1', 'PAR deficit')] })
        : new Promise((resolve, reject) => late.push({ resolve, reject }))
    })
    vi.mocked(axios.post).mockResolvedValue({ data: {} })
    await renderQueue()
    await settle(INTERVAL)
    expect(late).toHaveLength(1)

    fireEvent.click(screen.getByRole('button', { name: 'Dismiss' }))
    await settle()
    expect(screen.queryByText('PAR deficit')).toBeNull()
    await act(async () => {
      late[0].resolve({ data: [alert('a1', 'PAR deficit')] })
    })

    expect(screen.queryByText('PAR deficit')).toBeNull()
  })
})

describe('map page', () => {
  it('shows a new asset within the stated interval', async () => {
    serve({
      '/api/zones': [[zone]],
      '/api/assets': [[asset('P-001')], [asset('P-001'), asset('P-002')]],
    })
    render(<MapPage />)
    await settle()
    expect(screen.queryByText('P-002')).toBeNull()

    await settle(INTERVAL - 1)
    expect(screen.queryByText('P-002')).toBeNull()
    await settle(1)

    expect(screen.getByText('P-002')).toBeInTheDocument()
    expect(document.body.textContent).toContain('Refreshes every 10 seconds')
  })

  it('shows a changed availability, which does not touch the location times', async () => {
    const changed = { ...asset('P-001'), operational_status: 'in_use' }
    serve({
      '/api/zones': [[zone]],
      '/api/assets': [[asset('P-001')], [changed]],
    })
    render(<MapPage />)
    await settle()
    expect(
      screen.getByRole('button', { name: /P-001.*availability available/ }),
    ).toBeInTheDocument()

    await settle(INTERVAL)

    expect(
      screen.getByRole('button', { name: /P-001.*availability in_use/ }),
    ).toBeInTheDocument()
  })

  it('keeps the map and says so when a refresh fails', async () => {
    serve({
      '/api/zones': [[zone]],
      '/api/assets': [[asset('P-001')], new Error('offline'), [asset('P-001'), asset('P-002')]],
    })
    render(<MapPage />)
    await settle()

    await settle(INTERVAL)
    expect(screen.getByText('P-001')).toBeInTheDocument()
    expect(screen.getByText(/latest refresh failed/i)).toBeInTheDocument()

    await settle(INTERVAL)
    expect(screen.getByText('P-002')).toBeInTheDocument()
    expect(screen.queryByText(/latest refresh failed/i)).toBeNull()
  })

  it('never waits for ever on a request that does not answer', async () => {
    serve({ '/api/zones': [[zone]], '/api/assets': [[asset('P-001')]] })
    render(<MapPage />)
    await settle(INTERVAL)

    for (const [url, options] of vi.mocked(axios.get).mock.calls) {
      const timeout = (options as { timeout?: number } | undefined)?.timeout
      expect(timeout, String(url)).toBeGreaterThan(0)
      expect(timeout, String(url)).toBeLessThan(INTERVAL)
    }
  })
})
