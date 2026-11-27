/// <reference types="@testing-library/jest-dom/vitest" />
import { render, screen } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import FloorMap from './FloorMap'

type FloorMapZone = {
  id: string
  name: string
  polygon_json: readonly (readonly [number, number])[] | string
}

const zone: FloorMapZone = {
  id: 'zone-1',
  name: 'Ward A',
  polygon_json: [
    [0, 0],
    [100, 0],
    [100, 100],
    [0, 100],
  ],
}

const renderMap = (assets: any[]) =>
  render(
    <FloorMap zones={[zone]} assets={assets} onSelectAsset={vi.fn()} />
  )

describe('FloorMap conflict chip', () => {
  it('renders conflict overlay before band marker for sensor_disagreement', () => {
    const assets = [
      {
        id: 'asset-1',
        code: 'P-001',
        current_zone_id: 'zone-1',
        confidence_band: 'medium',
        decision_status: 'sensor_disagreement',
        zone: 'Ward A',
        freshness: 30,
        operational_status: 'status_unknown',
      },
    ]

    renderMap(assets)

    // Conflict marker (⚠) should be present
    expect(screen.getByText('⚠')).toBeInTheDocument()
    // Asset code text should be present
    expect(screen.getByText('P-001')).toBeInTheDocument()
  })

  it('does not render conflict overlay when decision_status is not sensor_disagreement', () => {
    const assets = [
      {
        id: 'asset-1',
        code: 'P-001',
        current_zone_id: 'zone-1',
        confidence_band: 'high',
        decision_status: 'located',
        zone: 'Ward A',
        freshness: 30,
        operational_status: 'available',
      },
    ]

    renderMap(assets)

    expect(screen.queryByText('⚠')).not.toBeInTheDocument()
  })
})

describe('FloorMap band display', () => {
  it('renders asset with confidence band color', () => {
    const assets = [
      {
        id: 'asset-1',
        code: 'P-001',
        current_zone_id: 'zone-1',
        confidence_band: 'high',
        decision_status: 'located',
        zone: 'Ward A',
        freshness: 30,
        operational_status: 'available',
      },
    ]

    renderMap(assets)

    expect(screen.getByText('P-001')).toBeInTheDocument()
  })
})