import type { ModelId } from './models'
import type { CategoryId } from './categories'
import type { StorageRootId } from './storage'

export type JobStatus =
  | 'queued'
  | 'running'
  | 'cancelling'
  | 'cancelled'
  | 'completed'
  | 'partial_success'
  | 'failed'
  | 'no_exported_clips'

export interface CreateJobRequest {
  model_id: ModelId
  category: CategoryId
  root_id: StorageRootId
  selected_paths: string[]
}

export interface DatasetJob {
  job_id: string
  model_id: ModelId
  category: CategoryId
  video_paths: string[]
  status: JobStatus
  created_at: string
  updated_at: string
  started_at: string | null
  finished_at: string | null
  progress: number
  current_stage: string
  processed_videos: number
  total_videos: number
  exported_clips: number
  archive_path: string | null
  error: string | null
}

export interface ActiveJobResponse {
  job: DatasetJob | null
}

export interface JobListResponse {
  total_records: number
  records: DatasetJob[]
  errors: {
    filename: string
    error: string
  }[]
}

export const ACTIVE_JOB_STATES: readonly JobStatus[] = [
  'queued',
  'running',
  'cancelling',
]

export const TERMINAL_JOB_STATES: readonly JobStatus[] = [
  'cancelled',
  'completed',
  'partial_success',
  'failed',
  'no_exported_clips',
]

export function isActiveJob(status: JobStatus): boolean {
  return ACTIVE_JOB_STATES.includes(status)
}

export function isTerminalJob(status: JobStatus): boolean {
  return TERMINAL_JOB_STATES.includes(status)
}

export function canDownloadJob(job: DatasetJob): boolean {
  return (
    (job.status === 'completed' ||
      job.status === 'partial_success') &&
    Boolean(job.archive_path)
  )
}
