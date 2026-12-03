import { useState } from 'react'
import {
  LoaderCircle, Cpu, Film, Layers,
  AlertCircle, StopCircle, Clock,
  ArrowRight,
} from 'lucide-react'
import { useDatasetJob } from '../hooks/useDatasetJob'
import { cancelDatasetJob } from '../services/api'
import { isTerminalJob } from '../types/jobs'
import type { DatasetJob } from '../types/jobs'

interface Props {
  jobId: string
  onComplete: (job: DatasetJob) => void
}

const stageLabels: Record<string, string> = {
  queued: 'Waiting to start',
  running: 'Starting worker',
  initializing: 'Initializing processing pipeline',
  processing_video: 'Processing source video',
  video_processed: 'Source video processed',
  finalizing: 'Finalizing dataset',
  creating_archive: 'Creating ZIP archive',
  cancelling: 'Stopping processing',
  cancelled: 'Processing cancelled',
  completed: 'Dataset completed',
  partial_success: 'Completed with warnings',
  failed: 'Processing failed',
  no_exported_clips: 'No eligible clips exported',
  interrupted: 'Processing interrupted',
}

export default function JobProgress({
  jobId,
  onComplete,
}: Props) {
  const { job, loading, error } = useDatasetJob(jobId)
  const [cancelling, setCancelling] = useState(false)
  const [cancelError, setCancelError] = useState('')
  const [confirmCancel, setConfirmCancel] = useState(false)

  async function handleCancel() {
    if (cancelling) return

    setCancelling(true)
    setCancelError('')
    setConfirmCancel(false)

    try {
      await cancelDatasetJob(jobId)
    } catch (err) {
      setCancelError(
        err instanceof Error ? err.message : 'Cancellation failed'
      )
    } finally {
      setCancelling(false)
    }
  }

  const terminal = job ? isTerminalJob(job.status) : false

  const progress = job
    ? Math.max(0, Math.min(100, job.progress))
    : 0

  return (
    <section>
      <div className="mb-8">
        <p className="mb-3 text-sm font-semibold tracking-widest text-blue-400">
          STEP 05 / DATASET PROCESSING
        </p>

        <h2 className="text-3xl font-bold">
          Dataset processing
        </h2>

        <p className="mt-3 text-studio-muted">
          Monitor your dataset preparation in real time.
        </p>
      </div>

      {loading && !job && (
        <div className="flex items-center gap-3 py-12 text-studio-muted">
          <LoaderCircle className="animate-spin" />
          Connecting to processing worker...
        </div>
      )}

      {error && (
        <div role="alert" className="mb-5 flex items-center gap-3 rounded-xl border border-amber-900 bg-amber-950/20 p-4 text-amber-400">
          <AlertCircle size={20} />
          <span>
            {error}. Retrying connection automatically...
          </span>
        </div>
      )}

      {job && (
        <div className="space-y-6">
          <div className="rounded-2xl border border-studio-border bg-studio-surface p-8">
            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                {terminal
                  ? <Cpu size={28} className="text-blue-400" />
                  : <LoaderCircle size={28} className="animate-spin text-blue-400" />}

                <div>
                  <h3 className="text-lg font-semibold">
                    {stageLabels[job.current_stage] ?? job.current_stage}
                  </h3>

                  <p className="mt-1 text-xs text-studio-muted">
                    Job ID: {job.job_id.slice(0, 12)}
                  </p>
                </div>
              </div>

              <span className="text-4xl font-bold text-blue-400">
                {progress.toFixed(1)}%
              </span>
            </div>

            <div
              role="progressbar"
              aria-label="Dataset processing progress"
              aria-valuenow={progress}
              aria-valuemin={0}
              aria-valuemax={100}
              className="mt-8 h-3 overflow-hidden rounded-full bg-studio-panel"
            >
              <div
                className="h-full rounded-full bg-blue-500 transition-all duration-500"
                style={{ width: `${progress}%` }}
              />
            </div>

            <p className="mt-4 text-sm text-studio-muted">
              Progress is calculated from completed source videos
              and dataset packaging stages.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            {[
              {
                label: 'Processed videos',
                value: `${job.processed_videos} / ${job.total_videos}`,
                icon: Film,
              },
              {
                label: 'Remaining videos',
                value: Math.max(0, job.total_videos - job.processed_videos),
                icon: Clock,
              },
              {
                label: 'Exported clips',
                value: job.exported_clips,
                icon: Layers,
              },
            ].map(({ label, value, icon: Icon }) => (
              <div
                key={label}
                className="rounded-xl border border-studio-border bg-studio-surface p-6"
              >
                <Icon size={24} className="mb-4 text-blue-400" />
                <p className="text-3xl font-bold">{value}</p>
                <p className="mt-2 text-sm text-studio-muted">{label}</p>
              </div>
            ))}
          </div>

          {job.error && (
            <div role="alert" className="rounded-xl border border-red-900 bg-red-950/30 p-5 text-red-400">
              {job.error}
            </div>
          )}

          {cancelError && (
            <div role="alert" className="rounded-xl border border-red-900 bg-red-950/30 p-5 text-red-400">
              {cancelError}
            </div>
          )}

          {!terminal && confirmCancel && job.status !== 'cancelling' && (
            <div className="rounded-xl border border-red-900 bg-red-950/20 p-6">
              <h3 className="font-semibold text-red-400">
                Cancel dataset processing?
              </h3>

              <p className="mt-3 text-sm text-studio-muted">
                The active worker will stop and unfinished dataset
                output will be removed. Source videos will be preserved.
              </p>

              <div className="mt-5 flex flex-wrap gap-3">
                <button
                  type="button"
                  onClick={() => setConfirmCancel(false)}
                  className="rounded-xl border border-studio-border px-5 py-3"
                >
                  Continue processing
                </button>

                <button
                  type="button"
                  onClick={handleCancel}
                  className="rounded-xl bg-red-600 px-5 py-3 font-semibold"
                >
                  Confirm cancellation
                </button>
              </div>
            </div>
          )}

          <div className="flex justify-end">
            {terminal ? (
              <button
                type="button"
                onClick={() => onComplete(job)}
                className="flex items-center gap-3 rounded-xl bg-blue-600 px-6 py-3 font-semibold"
              >
                View results
                <ArrowRight size={20} />
              </button>
            ) : (
              <button
                type="button"
                disabled={
                  cancelling ||
                  confirmCancel ||
                  job.status === 'cancelling'
                }
                onClick={() => setConfirmCancel(true)}
                className="flex items-center gap-3 rounded-xl border border-red-900 bg-red-950/20 px-6 py-3 font-semibold text-red-400 disabled:opacity-40"
              >
                {cancelling || job.status === 'cancelling'
                  ? <LoaderCircle size={20} className="animate-spin" />
                  : <StopCircle size={20} />}
                {cancelling || job.status === 'cancelling'
                  ? 'Cancelling...'
                  : 'Cancel processing'}
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  )
}
