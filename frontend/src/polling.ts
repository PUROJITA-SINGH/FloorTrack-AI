// Live updates are by polling: the map, inventory and alerts ask the API again
// every REFRESH_SECONDS. This is the interval stated in the README and shown on
// each page. A request that does not answer is given up after REQUEST_TIMEOUT_MS
// so that a page never waits for ever.
import { useCallback, useEffect, useRef, useState } from 'react'

export const REFRESH_SECONDS = 10
export const REFRESH_INTERVAL_MS = REFRESH_SECONDS * 1000
export const REQUEST_TIMEOUT_MS = 8_000

export function readOptions(signal?: AbortSignal) {
  return { signal, timeout: REQUEST_TIMEOUT_MS }
}

type Polled<T> = {
  data: T | null
  // Nothing has loaded yet and nothing has failed yet.
  loading: boolean
  // The latest request failed. Earlier data, if any, is kept.
  failed: boolean
  updatedAt: Date | null
  retry: () => void
}

// Loads at once, then every interval, one request at a time.
export function usePolled<T>(
  load: (signal: AbortSignal) => Promise<T>,
  intervalMs: number = REFRESH_INTERVAL_MS,
): Polled<T> {
  const [state, setState] = useState<{
    data: T | null
    failed: boolean
    updatedAt: Date | null
  }>({ data: null, failed: false, updatedAt: null })
  const loadRef = useRef(load)
  const runRef = useRef<() => void>(() => {})

  useEffect(() => {
    loadRef.current = load
  })

  useEffect(() => {
    const controller = new AbortController()
    let busy = false
    const run = async () => {
      if (busy) return
      busy = true
      try {
        const data = await loadRef.current(controller.signal)
        if (controller.signal.aborted) return
        setState({ data, failed: false, updatedAt: new Date() })
      } catch {
        if (controller.signal.aborted) return
        setState((previous) => ({ ...previous, failed: true }))
      } finally {
        busy = false
      }
    }
    runRef.current = () => void run()
    void run()
    const intervalId = window.setInterval(() => void run(), intervalMs)
    return () => {
      controller.abort()
      window.clearInterval(intervalId)
    }
  }, [intervalMs])

  const retry = useCallback(() => runRef.current(), [])

  return {
    data: state.data,
    loading: state.updatedAt === null && !state.failed,
    failed: state.failed,
    updatedAt: state.updatedAt,
    retry,
  }
}
