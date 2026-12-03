import type { CategoriesResponse } from '../types/categories'
import type {
  ModelId,
  ModelsResponse,
  ModelProfileResponse,
} from '../types/models'

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers)

  headers.set('Accept', 'application/json')

  const method = (options.method ?? 'GET').toUpperCase()

  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    headers.set('X-Dataset-Studio', '1')
  }

  const response = await fetch(`/api${path}`, {
    ...options,
    headers,
    credentials: 'same-origin',
    cache: 'no-store',
  })

  if (!response.ok) {
    let message = `Request failed (${response.status})`

    try {
      const error = await response.json()

      if (typeof error.detail === 'string') {
        message = error.detail
      }
    } catch {
      // Preserve the default HTTP error message.
    }

    throw new ApiError(message, response.status)
  }

  return response.json() as Promise<T>
}

export function getModels() {
  return apiRequest<ModelsResponse>('/models')
}

export function getModelProfile(modelId: ModelId) {
  return apiRequest<ModelProfileResponse>(
    `/models/${encodeURIComponent(modelId)}`,
  )
}

export function getCategories() {
  return apiRequest<CategoriesResponse>('/categories')
}

import type {
  StorageRootId,
  StorageRootsResponse,
  StorageBrowseResponse,
  VideoSelectionRequest,
  VideoSelectionResponse,
} from '../types/storage'

export function getStorageRoots() {
  return apiRequest<StorageRootsResponse>('/storage/roots')
}

export function browseStorage(
  rootId: StorageRootId,
  path = '',
) {
  const params = new URLSearchParams({
    root_id: rootId,
    path,
  })

  return apiRequest<StorageBrowseResponse>(
    `/storage/browse?${params.toString()}`,
  )
}

export function selectVideos(
  selection: VideoSelectionRequest,
) {
  return apiRequest<VideoSelectionResponse>(
    '/storage/select',
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(selection),
    },
  )
}

import type {
  CreateJobRequest,
  DatasetJob,
  ActiveJobResponse,
  JobListResponse,
} from '../types/jobs'

export function createDatasetJob(
  request: CreateJobRequest
): Promise<DatasetJob> {
  return apiRequest<DatasetJob>('/jobs', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(request),
  })
}

export function getDatasetJob(
  jobId: string
): Promise<DatasetJob> {
  return apiRequest<DatasetJob>(
    `/jobs/${encodeURIComponent(jobId)}`
  )
}

export function getActiveDatasetJob(): Promise<ActiveJobResponse> {
  return apiRequest<ActiveJobResponse>('/jobs/active')
}

export function listDatasetJobs(): Promise<JobListResponse> {
  return apiRequest<JobListResponse>('/jobs')
}

export function cancelDatasetJob(
  jobId: string
): Promise<DatasetJob> {
  return apiRequest<DatasetJob>(
    `/jobs/${encodeURIComponent(jobId)}/cancel`,
    {
      method: 'POST',
    }
  )
}

export function getDatasetDownloadUrl(jobId: string): string {
  return `/api/jobs/${encodeURIComponent(jobId)}/download`
}
