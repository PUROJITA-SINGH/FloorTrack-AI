/// <reference types="@testing-library/jest-dom/vitest" />
import { render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import AssetDetailDrawer from './AssetDetailDrawer'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(() => Promise.resolve({ data: null })),
    post: vi.fn(() => Promise.resolve({ data: {} })),
  },
}))

const baseAsset = {
  id: '00000000-0000-0000-0000-000000000001',
  code: 'P-001',
  zone: 'Ward A',
  confidence_band: 'medium',
  confidence: 0.65,
  decision_status: 'sensor_disagreement',
  freshness: 45,
  camera_coverage: 80,
  camera_last_seen: new Date().toISOString(),
  last_fusion_at: new Date().toISOString(),
  operational_status: 'status_unknown',
  status_source: null,
  status_confirmed_at: null,
  status_stale_after: null,
  status_actor: null,
  status_reason: null,
  camera_zone: 'Ward A',
  ble_zone: 'Ward A',
  gateway_count: 2,
  ble_quality: 0.9,
  disagreement_reason: 'Camera and BLE report different zones',
  evidence_links: [],
  alerts: [],
}

const renderDrawer = (asset: object) =>
  render(<AssetDetailDrawer asset={asset as any} onClose={vi.fn()} />)

describe('AssetDetailDrawer conflict chip', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders sensor_disagreement chip before band styling', async () => {
    renderDrawer(baseAsset)

    const conflictChip = await screen.findByText('Sensor disagreement')
    const bandChip = await screen.findByText('MEDIUM')

    expect(conflictChip).toBeInTheDocument()
    expect(bandChip).toBeInTheDocument()

    // sensor_disagreement must appear before band in document order
    const container = document.querySelector('.asset-detail-drawer')!
    const containerText = container.textContent ?? ''
    const conflictPos = containerText.indexOf('Sensor disagreement')
    const bandPos = containerText.indexOf('MEDIUM')
    expect(conflictPos).toBeGreaterThanOrEqual(0)
    expect(bandPos).toBeGreaterThanOrEqual(0)
    expect(conflictPos).toBeLessThan(bandPos)
  })

  it('does not render conflict chip when decision_status is not sensor_disagreement', async () => {
    renderDrawer({ ...baseAsset, decision_status: 'located' })

    await waitFor(() => {
      expect(screen.queryByText('Sensor disagreement')).not.toBeInTheDocument()
    })
  })
})

describe('AssetDetailDrawer band display', () => {
  it('shows band as a word with the uncalibrated score', async () => {
    renderDrawer(baseAsset)

    expect(await screen.findByText('MEDIUM')).toBeInTheDocument()
    expect(
      await screen.findByText('Uncalibrated evidence score: 0.65')
    ).toBeInTheDocument()
  })

  it('shows stale band when confidence_band is stale', async () => {
    renderDrawer({ ...baseAsset, confidence_band: 'stale', confidence: 0.2 })

    expect(await screen.findByText('STALE')).toBeInTheDocument()
  })
})

describe('AssetDetailDrawer status display', () => {
  it('shows status_unknown distinctly from available', async () => {
    renderDrawer(baseAsset)

    // status_unknown renders as 'Unknown' via displayStatus
    expect(await screen.findByText('Unknown')).toBeInTheDocument()
    expect(await screen.findByText('Not confirmed')).toBeInTheDocument()
  })

  it('shows available status with confirming details', async () => {
    renderDrawer({
      ...baseAsset,
      operational_status: 'available',
      status_source: 'user',
      status_confirmed_at: new Date().toISOString(),
      status_actor: 'test_user',
    })

    expect(await screen.findByText('Available')).toBeInTheDocument()
    const bodyText = document.body.textContent ?? ''
    expect(bodyText).toMatch(/Confirmed by/)
    expect(bodyText).toMatch(/test_user/)
  })
})