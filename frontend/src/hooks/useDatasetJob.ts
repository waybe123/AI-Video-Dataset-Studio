import { useEffect, useState } from 'react'
import { getDatasetJob } from '../services/api'
import { isTerminalJob } from '../types/jobs'
import type { DatasetJob } from '../types/jobs'

const POLLING_INTERVAL = 1500
const RETRY_INTERVAL = 3000

export function useDatasetJob(jobId: string) {
  const [job, setJob] = useState<DatasetJob | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout> | undefined

    async function poll() {
      try {
        const result = await getDatasetJob(jobId)

        if (!active) return

        setJob(result)
        setError('')
        setLoading(false)

        if (!isTerminalJob(result.status)) {
          timer = setTimeout(poll, POLLING_INTERVAL)
        }
      } catch (err) {
        if (!active) return

        setError(
          err instanceof Error
            ? err.message
            : 'Unable to retrieve job status'
        )

        setLoading(false)
        timer = setTimeout(poll, RETRY_INTERVAL)
      }
    }

    void poll()

    return () => {
      active = false

      if (timer !== undefined) {
        clearTimeout(timer)
      }
    }
  }, [jobId])

  return {
    job: job?.job_id === jobId ? job : null,
    loading,
    error,
  }
}
