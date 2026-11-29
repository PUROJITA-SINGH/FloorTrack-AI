/// <reference types="@testing-library/jest-dom/vitest" />
import axios from 'axios'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import SensorHealthPage from './SensorHealthPage'

vi.mock('axios', () => ({ default: { get: vi.fn() } }))

const zones = [{ id: 'zone-a', name: 'Ward A' }]

const sensor = (overrides: Record<string, unknown> = {}) => ({
  id: 'cam-1',
  type: 'camera',
  name: 'CAM-1',
  heartbeat_status: 'active',
  last_heartbeat_at: new Date().toISOString(),
  heartbeat_timeout_s: 60,
  last_detection_at: null,
  coverage_zone_ids: ['zone-a'],
  ...overrides,
})

type Reply = () => Promise<{ data: unknown }>

const respond = (sensors: Reply, zoneReply: Reply = async () => ({ data: zones })) => {
  vi.mocked(axios.get).mockImplementation((url: string) =>
    url === '/api/v1/sensors' ? sensors() : zoneReply(),
  )
}

const withSensors = (...list: unknown[]) =>
  respond(async () => ({ data: { sensors: list } }))

const row = async (name: string) =>
  (await screen.findByRole('rowheader', { name: new RegExp(name) })).closest('tr')!

describe('SensorHealthPage', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  it('shows heartbeat status and detection as separate values', async () => {
    withSensors(
      sensor({
        heartbeat_status: 'offline',
        last_heartbeat_at: new Date(Date.now() - 10 * 60_000).toISOString(),
        last_detection_at: new Date(Date.now() - 5_000).toISOString(),
      }),
      sensor({ id: 'cam-2', name: 'CAM-2' }),
    )
    render(<SensorHealthPage />)

    const stale = within(await row('CAM-1')).getAllByRole('cell')
    expect(stale[0]).toHaveTextContent('Offline')
    expect(stale[0]).toHaveTextContent('Heartbeats have stopped')
    expect(stale[1]).toHaveTextContent('10 min ago')
    expect(stale[2]).toHaveTextContent('60 s')
    expect(stale[3]).toHaveTextContent(/[0-9]+ s ago/)
    expect(await screen.findAllByText('Ward A')).toHaveLength(2)
    expect(stale[4]).toHaveTextContent('Ward A')

    const idle = within(await row('CAM-2')).getAllByRole('cell')
    expect(idle[0]).toHaveTextContent('Active')
    expect(idle[3]).toHaveTextContent('No detections recorded')
  })

  it('shows degraded and never-received states in words', async () => {
    withSensors(
      sensor({ heartbeat_status: 'degraded' }),
      sensor({
        id: 'gw-1',
        type: 'gateway',
        name: 'GW-1',
        heartbeat_status: 'offline',
        last_heartbeat_at: null,
        coverage_zone_ids: [],
      }),
    )
    render(<SensorHealthPage />)

    expect(await row('CAM-1')).toHaveTextContent('Heartbeat is late')
    const gateway = await row('GW-1')
    expect(gateway).toHaveTextContent('No heartbeat received yet')
    expect(gateway).toHaveTextContent('Never received')
    expect(gateway).toHaveTextContent('Not zone-based')
  })

  it('never labels an asset missing when devices are offline', async () => {
    withSensors(sensor({ heartbeat_status: 'offline', last_heartbeat_at: null }))
    render(<SensorHealthPage />)

    expect(await screen.findByText(/Devices: 1 offline/)).toHaveTextContent(
      'are not changed by a device outage',
    )
    expect(screen.getByText('Coverage may be reduced')).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/missing|lost/i)
  })

  it('shows no outage notice when every heartbeat is on time', async () => {
    withSensors(sensor())
    render(<SensorHealthPage />)

    await row('CAM-1')
    expect(screen.queryByText(/Coverage may be reduced/)).not.toBeInTheDocument()
  })

  it('shows loading copy while waiting', () => {
    // Neither request settles, so nothing updates after the test has finished.
    respond(
      () => new Promise(() => {}),
      () => new Promise(() => {}),
    )
    render(<SensorHealthPage />)

    expect(screen.getByText('Loading sensor health…')).toBeInTheDocument()
  })

  it('has explicit empty copy', async () => {
    withSensors()
    render(<SensorHealthPage />)

    expect(await screen.findByText(/No sensors are registered/)).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('has explicit error copy and shows no device values', async () => {
    respond(() => Promise.reject(new Error('offline')))
    render(<SensorHealthPage />)

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Device status is unknown',
    )
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByText(/No sensors are registered/)).not.toBeInTheDocument()
  })

  it('treats an unexpected response as an error, not as empty', async () => {
    respond(async () => ({ data: '<!doctype html>' }))
    render(<SensorHealthPage />)

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load')
    expect(screen.queryByText(/No sensors are registered/)).not.toBeInTheDocument()
  })

  it('marks old values as out of date when a refresh fails', async () => {
    withSensors(sensor())
    render(<SensorHealthPage />)
    await row('CAM-1')

    respond(() => Promise.reject(new Error('offline')))
    fireEvent.click(screen.getByRole('button', { name: 'Refresh' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('may be out of date')
    expect(await row('CAM-1')).toBeInTheDocument()
  })

  it('clears the error after a successful refresh', async () => {
    respond(() => Promise.reject(new Error('offline')))
    render(<SensorHealthPage />)
    await screen.findByRole('alert')

    withSensors(sensor())
    fireEvent.click(screen.getByRole('button', { name: 'Refresh' }))

    await row('CAM-1')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('still shows device health when zone names cannot be loaded', async () => {
    respond(
      async () => ({ data: { sensors: [sensor()] } }),
      () => Promise.reject(new Error('zones unavailable')),
    )
    render(<SensorHealthPage />)

    expect(await row('CAM-1')).toHaveTextContent('1 zone (names unavailable)')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})
