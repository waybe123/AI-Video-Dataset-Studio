import {
  CheckCircle2, AlertTriangle, XCircle,
  Download, Film, Layers, Clock, Plus,
} from 'lucide-react'
import { getDatasetDownloadUrl } from '../services/api'
import { canDownloadJob } from '../types/jobs'
import type { DatasetJob } from '../types/jobs'

interface Props {
  job: DatasetJob
  onNewDataset: () => void
}

function formatDuration(job: DatasetJob): string {
  if (!job.started_at || !job.finished_at) {
    return 'Unavailable'
  }

  const seconds = Math.max(0, Math.round(
    (Date.parse(job.finished_at) -
      Date.parse(job.started_at)) / 1000
  ))

  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  const remaining = seconds % 60

  return `${hours ? `${hours}h ` : ''}${minutes}m ${remaining}s`
}

export default function DatasetResults({
  job,
  onNewDataset,
}: Props) {
  const downloadable = canDownloadJob(job)
  const completed = job.status === 'completed'
  const partial = job.status === 'partial_success'

  const title = {
    completed: 'Your dataset is ready',
    partial_success: 'Dataset completed with warnings',
    cancelled: 'Processing cancelled',
    failed: 'Dataset processing failed',
    no_exported_clips: 'No eligible clips exported',
    queued: 'Dataset queued',
    running: 'Dataset processing',
    cancelling: 'Dataset cancelling',
  }[job.status]

  const StatusIcon = completed
    ? CheckCircle2
    : partial || job.status === 'no_exported_clips'
      ? AlertTriangle
      : XCircle

  const statusColor = completed
    ? 'text-green-400'
    : partial || job.status === 'no_exported_clips'
      ? 'text-amber-400'
      : 'text-red-400'

  return (
    <section>
      <div className="mb-8">
        <p className="mb-3 text-sm font-semibold tracking-widest text-blue-400">
          STEP 06 / DATASET RESULTS
        </p>

        <h2 className="text-3xl font-bold">
          Dataset results
        </h2>

        <p className="mt-3 text-studio-muted">
          Review the processing outcome and download your dataset.
        </p>
      </div>

      <div className="rounded-2xl border border-studio-border bg-studio-surface p-10 text-center">
        <StatusIcon
          size={64}
          className={`mx-auto mb-6 ${statusColor}`}
        />

        <h3 className="text-3xl font-bold">
          {title}
        </h3>

        <p className="mt-3 text-sm text-studio-muted">
          Job ID: {job.job_id}
        </p>

        {downloadable && (
          <a
            href={getDatasetDownloadUrl(job.job_id)}
            className="mx-auto mt-8 inline-flex items-center gap-3 rounded-xl bg-blue-600 px-8 py-4 text-lg font-semibold text-white hover:bg-blue-500"
          >
            <Download size={24} />
            Download dataset ZIP
          </a>
        )}
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-3">
        {[
          {
            label: 'Processed videos',
            value: `${job.processed_videos} / ${job.total_videos}`,
            icon: Film,
          },
          {
            label: downloadable ? 'Exported clips' : 'Clips before termination',
            value: job.exported_clips,
            icon: Layers,
          },
          {
            label: 'Processing duration',
            value: formatDuration(job),
            icon: Clock,
          },
        ].map(({ label, value, icon: Icon }) => (
          <div
            key={label}
            className="rounded-xl border border-studio-border bg-studio-surface p-6"
          >
            <Icon size={24} className="mb-4 text-blue-400" />
            <p className="text-2xl font-bold">{value}</p>
            <p className="mt-2 text-sm text-studio-muted">
              {label}
            </p>
          </div>
        ))}
      </div>

      <div className="mt-6 rounded-xl border border-studio-border bg-studio-surface p-6">
        <h3 className="mb-5 text-xl font-semibold">
          Dataset information
        </h3>

        <dl className="space-y-4 text-sm">
          {[
            ['Target model', job.model_id],
            ['Category', job.category],
            ['Status', job.status.replaceAll('_', ' ')],
            ['Output format', downloadable ? 'ZIP archive' : 'No downloadable archive'],
          ].map(([label, value]) => (
            <div
              key={label}
              className="flex flex-wrap justify-between gap-2 border-b border-studio-border pb-3"
            >
              <dt className="text-studio-muted">{label}</dt>
              <dd className="font-medium">{value}</dd>
            </div>
          ))}
        </dl>
      </div>

      {partial && (
        <div className="mt-6 rounded-xl border border-amber-900 bg-amber-950/20 p-5">
          <h3 className="font-semibold text-amber-400">
            Partial processing success
          </h3>

          <p className="mt-2 text-sm text-studio-muted">
            Some processing operations failed. Successfully exported
            clips are available in the dataset archive.
            Review the included processing report.
          </p>
        </div>
      )}

      {job.error && (
        <div role="alert" className="mt-6 rounded-xl border border-red-900 bg-red-950/30 p-5 text-red-400">
          {job.error}
        </div>
      )}

      {downloadable && (
        <div className="mt-6 rounded-xl border border-studio-border bg-studio-panel p-5">
          <h3 className="font-semibold">
            Before training
          </h3>

          <p className="mt-2 text-sm leading-relaxed text-studio-muted">
            Extract the ZIP archive and review the included model-specific
            configuration, captions and dataset manifest.
            End-to-end training compatibility has not yet been verified.
          </p>

          {job.model_id === 'mochi1' && (
            <p className="mt-3 text-sm text-amber-400">
              Mochi 1 requires additional embedding preparation.
              Follow the included embedding instructions.
            </p>
          )}
        </div>
      )}

      <div className="mt-8 flex justify-end">
        <button
          type="button"
          onClick={onNewDataset}
          className="flex items-center gap-3 rounded-xl border border-studio-border bg-studio-surface px-6 py-3 font-semibold"
        >
          <Plus size={20} />
          Create new dataset
        </button>
      </div>
    </section>
  )
}
