/// <reference types="@testing-library/jest-dom/vitest" />
import axios from 'axios'
import { render, screen, within } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import InventoryPage from './InventoryPage'

vi.mock('axios', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const row = (zone: string, overrides: Record<string, number> = {}) => ({
  zone_name: zone,
  asset_type_name: 'Infusion Pump',
  usable_count: 5,
  in_use_count: 0,
  maintenance_count: 0,
  status_unknown_count: 0,
  par_count: 5,
  deficit_count: 0,
  surplus_count: 0,
  ...overrides,
})

const imbalance = [
  row('Storage', {
    usable_count: 7,
    surplus_count: 2,
    status_unknown_count: 4,
    in_use_count: 1,
    maintenance_count: 3,
  }),
  row('Ward A', { usable_count: 7, par_count: 10, deficit_count: 3 }),
  row('Ward B'),
]

const transfer = (code: string) => ({
  source_zone: 'Storage',
  destination_zone: 'Ward A',
  asset_id: `id-${code}`,
  asset_code: code,
  asset_type: 'Infusion Pump',
  status: 'draft',
  requires_human_confirmation: true,
})

type Reply = () => Promise<{ data: unknown }>

const ok =
  (data: unknown): Reply =>
  async () => ({ data })
const fail: Reply = () => Promise.reject(new Error('offline'))

const respond = (inventory: Reply, transfers: Reply = ok([])) => {
  vi.mocked(axios.get).mockImplementation((url: string) => {
    if (url === '/api/inventory') return inventory()
    if (url === '/api/inventory/recommendations') return transfers()
    return Promise.resolve({ data: [] })
  })
}

const cells = async (zone: string) =>
  within((await screen.findByRole('cell', { name: zone })).closest('tr')!)
    .getAllByRole('cell')
    .map((cell) => cell.textContent)

const section = async () =>
  (
    await screen.findByRole('heading', { name: 'Recommended transfers' })
  ).closest('section')!

describe('InventoryPage', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  it('shows every count with surplus, deficit and at-PAR balances', async () => {
    respond(ok(imbalance))
    render(<InventoryPage />)

    // usable, in use, maintenance, status unknown, PAR, balance
    expect((await cells('Storage')).slice(2)).toEqual(
      ['7', '1', '3', '4', '5', 'Surplus of 2'],
    )
    expect((await cells('Ward A')).at(-1)).toBe('Deficit of 3')
    expect((await cells('Ward B')).at(-1)).toBe('At PAR')
  })

  it('calls a total with both surplus and deficit an imbalance', async () => {
    // Totals are 19 usable against PAR 20, but the zones are what matter.
    respond(ok(imbalance))
    render(<InventoryPage />)

    expect(await screen.findByText('Imbalance')).toBeInTheDocument()
  })

  it('lists the transfers the API recommends, marked as drafts', async () => {
    respond(ok(imbalance), ok([transfer('P-001'), transfer('P-002')]))
    render(<InventoryPage />)

    const items = await within(await section()).findAllByRole('listitem')
    expect(items).toHaveLength(2)
    expect(items[0]).toHaveTextContent(
      'P-001 (Infusion Pump): Storage to Ward A · Draft',
    )
    expect(await section()).toHaveTextContent('Nothing is moved automatically')
    expect(await section()).toHaveTextContent('cover 2 of 3 units in deficit')
    expect(screen.queryByRole('button', { name: /transfer/i })).toBeNull()
    expect(axios.post).not.toHaveBeenCalled()
  })

  it('invents no transfer when no surplus can cover a deficit', async () => {
    respond(ok([row('Ward A', { usable_count: 0, deficit_count: 5 })]))
    render(<InventoryPage />)

    expect(
      await screen.findByText(/no zone has a surplus of the asset type/),
    ).toBeInTheDocument()
    expect(within(await section()).queryByRole('listitem')).toBeNull()
  })

  it('says so when there is no deficit', async () => {
    respond(ok([row('Ward B')]))
    render(<InventoryPage />)

    expect(
      await screen.findByText('No recommended transfers: no zone has a deficit.'),
    ).toBeInTheDocument()
  })

  it('shows a transfer error, not an empty result', async () => {
    respond(ok(imbalance), fail)
    render(<InventoryPage />)

    expect(
      await screen.findByText(/Could not load recommended transfers/),
    ).toBeInTheDocument()
    expect(screen.queryByText(/No recommended transfers/)).toBeNull()
    expect(await cells('Ward A')).toContain('Deficit of 3')
  })

  it('shows an inventory error without a table or transfer claims', async () => {
    respond(fail)
    render(<InventoryPage />)

    expect(
      await screen.findByText(/Could not load inventory/),
    ).toBeInTheDocument()
    expect(screen.queryByRole('table')).toBeNull()
    expect(screen.queryByText(/recommended transfers/i)).toBeNull()
  })

  it('treats an unexpected response as an error', async () => {
    respond(ok('<!doctype html>'))
    render(<InventoryPage />)

    expect(
      await screen.findByText(/Could not load inventory/),
    ).toBeInTheDocument()
    expect(screen.queryByText(/No inventory data/)).toBeNull()
  })

  it('loads alerts only after the inventory has brought them up to date', async () => {
    let finishInventory!: (reply: { data: unknown }) => void
    respond(() => new Promise((resolve) => (finishInventory = resolve)))
    render(<InventoryPage />)
    const requested = () =>
      vi.mocked(axios.get).mock.calls.map(([url]) => url)

    expect(requested()).not.toContain('/api/alerts')
    finishInventory({ data: imbalance })

    expect(await screen.findByText(/No open alerts/)).toBeInTheDocument()
    expect(requested()).toContain('/api/alerts')
  })

  it('uses neutral wording and does not claim PAR is met without alerts', async () => {
    respond(ok(imbalance), ok([transfer('P-001')]))
    render(<InventoryPage />)

    await within(await section()).findAllByRole('listitem')
    expect(await screen.findByText(/No open alerts/)).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(
      /hoard|neglig|theft|stolen|PAR levels are met/i,
    )
  })
})
