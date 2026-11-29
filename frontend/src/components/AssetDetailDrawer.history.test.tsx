/// <reference types="@testing-library/jest-dom/vitest" />
import axios from 'axios'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import AssetDetailDrawer from './AssetDetailDrawer'

vi.mock('axios', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const asset = {
  id: '00000000-0000-0000-0000-000000000001',
  code: 'P-001',
  zone: 'Ward A',
  confidence_band: 'high',
  operational_status: 'status_unknown',
  status_confirmed_at: null,
}

const expiry = {
  id: 'h2',
  status: 'status_unknown',
  source: 'workflow_adapter',
  actor: 'status-expiry-sweep',
  adapter_name: 'status-expiry-sweep',
  reason: 'confirmation window elapsed',
  created_at: '2026-11-29T06:00:00Z',
}

const confirmation = {
  id: 'h1',
  status: 'available',
  source: 'user',
  actor: 'unit manager',
  // What the API really stores when a person gives no adapter name.
  adapter_name: 'user',
  reason: 'cleaned and checked',
  created_at: '2026-11-28T06:00:00Z',
}

type Reply = () => Promise<{ data: unknown }>

const respond = (history: Reply) => {
  vi.mocked(axios.get).mockImplementation((url: string) =>
    url.endsWith('/status-history')
      ? history()
      : Promise.resolve({ data: url.endsWith('/history') ? [] : null }),
  )
}

const renderDrawer = () =>
  render(<AssetDetailDrawer asset={asset} onClose={vi.fn()} />)

const section = async () =>
  (await screen.findByRole('heading', { name: 'Status history' })).closest(
    'section',
  )!

const historyRequests = () =>
  vi
    .mocked(axios.get)
    .mock.calls.filter(([url]) => url.endsWith('/status-history'))

describe('AssetDetailDrawer status history', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  it('shows source, actor or adapter, reason and time for each entry', async () => {
    respond(async () => ({ data: [expiry, confirmation] }))
    renderDrawer()

    const entries = await within(await section()).findAllByRole('listitem')
    expect(entries).toHaveLength(2)

    expect(entries[0]).toHaveTextContent('Unknown')
    expect(entries[0]).toHaveTextContent('Source: Workflow adapter')
    expect(entries[0]).toHaveTextContent('Adapter: status-expiry-sweep')
    expect(entries[0]).toHaveTextContent('Reason: confirmation window elapsed')
    expect(entries[0]).not.toHaveTextContent('Actor:')

    expect(entries[1]).toHaveTextContent('Available')
    expect(entries[1]).toHaveTextContent('Source: User')
    expect(entries[1]).toHaveTextContent('Actor: unit manager')
    expect(entries[1]).not.toHaveTextContent('Adapter:')
    expect(entries[1]).toHaveTextContent('Reason: cleaned and checked')
    expect(entries[1].querySelector('time')).toHaveAttribute(
      'datetime',
      confirmation.created_at,
    )
    expect(historyRequests()[0][0]).toBe(
      `/api/assets/${asset.id}/status-history`,
    )
  })

  it('does not present an old confirmation as the current status', async () => {
    respond(async () => ({ data: [expiry, confirmation] }))
    renderDrawer()

    await within(await section()).findAllByRole('listitem')
    const current = screen
      .getByRole('heading', { name: 'Operational status' })
      .closest('section')!
    expect(current).toHaveTextContent('Not confirmed')
    expect(current).not.toHaveTextContent('unit manager')
    expect(await section()).toHaveTextContent('does not mean the asset')
  })

  it('has explicit empty copy', async () => {
    respond(async () => ({ data: [] }))
    renderDrawer()

    expect(
      await screen.findByText('No status changes recorded.'),
    ).toBeInTheDocument()
  })

  it('shows an error, not an empty history, and can retry', async () => {
    respond(() => Promise.reject(new Error('offline')))
    renderDrawer()

    expect(
      await screen.findByText('Could not load status history.'),
    ).toBeInTheDocument()
    expect(
      screen.queryByText('No status changes recorded.'),
    ).not.toBeInTheDocument()

    respond(async () => ({ data: [confirmation] }))
    fireEvent.click(
      screen.getByRole('button', { name: 'Retry status history' }),
    )

    expect(await screen.findByText('Actor: unit manager')).toBeInTheDocument()
  })

  it('treats an unexpected response as an error', async () => {
    respond(async () => ({ data: '<!doctype html>' }))
    renderDrawer()

    expect(
      await screen.findByText('Could not load status history.'),
    ).toBeInTheDocument()
  })

  it('loads the history again after availability is confirmed', async () => {
    respond(async () => ({ data: [] }))
    vi.mocked(axios.post).mockResolvedValue({
      data: {
        status: 'available',
        source: 'user',
        confirmed_at: '2026-11-29T07:00:00Z',
        stale_after: '2026-11-30T07:00:00Z',
      },
    })
    renderDrawer()
    await screen.findByText('No status changes recorded.')

    respond(async () => ({ data: [confirmation] }))
    fireEvent.click(screen.getByRole('button', { name: 'Confirm available' }))

    expect(await screen.findByText('Actor: unit manager')).toBeInTheDocument()
    expect(historyRequests().length).toBeGreaterThan(1)
  })

  it('never shows one asset the history of another', async () => {
    respond(async () => ({ data: [confirmation] }))
    const view = renderDrawer()
    await screen.findByText('Actor: unit manager')

    // Nothing for the second asset settles, so no update outlives the test.
    vi.mocked(axios.get).mockImplementation(() => new Promise(() => {}))
    view.rerender(
      <AssetDetailDrawer
        asset={{ ...asset, id: 'other-asset', code: 'P-002' }}
        onClose={vi.fn()}
      />,
    )

    expect(screen.queryByText('Actor: unit manager')).not.toBeInTheDocument()
  })
})
