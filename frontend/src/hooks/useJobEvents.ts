import { useEffect, useMemo, useState } from 'react'
import { API_BASE } from '../services/api'
import type { JobEvent } from '../types'

export function useJobEvents(jobId: string | null) {
  const [events, setEvents] = useState<JobEvent[]>([])
  const [status, setStatus] = useState<'idle' | 'streaming' | 'done' | 'error'>('idle')

  useEffect(() => {
    if (!jobId) {
      setEvents([])
      setStatus('idle')
      return
    }

    const source = new EventSource(`${API_BASE}/jobs/${jobId}/events`)
    setEvents([])
    setStatus('streaming')

    const handleMessage = (event: MessageEvent) => {
      const payload = JSON.parse(event.data) as JobEvent
      setEvents((current) => {
        if (current.some((item) => item.id === payload.id)) {
          return current
        }
        return [...current, payload]
      })
      if (payload.type === 'job_succeeded' || payload.type === 'job_failed') {
        setStatus(payload.type === 'job_succeeded' ? 'done' : 'error')
        source.close()
      }
    }

    const handlers = ['job_created', 'stage_started', 'stage_completed', 'insight', 'artifact_created', 'job_succeeded', 'job_failed']
    handlers.forEach((name) => source.addEventListener(name, handleMessage))
    source.onerror = () => setStatus((current) => (current === 'done' ? current : 'error'))

    return () => {
      handlers.forEach((name) => source.removeEventListener(name, handleMessage))
      source.close()
    }
  }, [jobId])

  const latestTerminalEvent = useMemo(
    () => [...events].reverse().find((event) => event.type === 'job_succeeded' || event.type === 'job_failed') ?? null,
    [events],
  )

  return { events, status, latestTerminalEvent }
}
