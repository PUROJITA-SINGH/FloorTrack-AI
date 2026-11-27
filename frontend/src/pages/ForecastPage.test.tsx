/// <reference types="@testing-library/jest-dom/vitest" />
import axios from 'axios'
import { render, screen } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import ForecastPage from './ForecastPage'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(() => Promise.resolve({ data: null })),
  },
}))

const renderForecast = (forecast: any) => {
  vi.mocked(axios.get).mockResolvedValueOnce({ data: forecast })
  return render(<ForecastPage />)
}

describe('ForecastPage forecast display', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows calibrated=false and shortfall units, with no percentage', async () => {
    const forecast = {
      demand: 10,
      projected_usable: 7,
      shortfall_units: 3,
      shortage_indicator: 0.43,
      calibrated: false,
      band: 'moderate' as const,
      reason: 'Projected usable falls short of demand',
    }

    renderForecast(forecast)

    expect(await screen.findByText('false')).toBeInTheDocument()
    expect(await screen.findByText('3')).toBeInTheDocument()
    // No percentage sign should appear anywhere in the document
    expect(document.body.textContent).not.toMatch(/\d+%/)
  })

  it('shows shortage indicator as a number, not a percentage', async () => {
    const forecast = {
      demand: 10,
      projected_usable: 7,
      shortfall_units: 3,
      shortage_indicator: 0.43,
      calibrated: false,
      band: 'moderate' as const,
      reason: 'Shortage projected',
    }

    renderForecast(forecast)

    expect(await screen.findByText('0.43')).toBeInTheDocument()
    expect(screen.queryByText(/43%/)).not.toBeInTheDocument()
  })

  it('renders forecast band as a word', async () => {
    const forecast = {
      demand: 10,
      projected_usable: 7,
      shortfall_units: 3,
      shortage_indicator: 0.43,
      calibrated: false,
      band: 'critical' as const,
      reason: 'Critical shortage',
    }

    renderForecast(forecast)

    expect(await screen.findByText('critical', { exact: true })).toBeInTheDocument()
  })
})