export type StorageRootId = 'datasets' | 'uploads'

export interface StorageRoot {
  id: StorageRootId
  name: string
  available: boolean
}

export interface StorageRootsResponse {
  roots: StorageRoot[]
}

export interface StorageEntry {
  name: string
  path: string
  type: 'directory' | 'video'
  size_bytes: number | null
}

export interface StorageBrowseResponse {
  root_id: StorageRootId
  current_path: string
  entries: StorageEntry[]
}

export interface SelectedVideo {
  filename: string
  root_id: StorageRootId
  path: string
  size_bytes: number
}

export interface VideoSelectionRequest {
  root_id: StorageRootId
  selected_paths: string[]
}

export interface VideoSelectionResponse {
  root_id: StorageRootId
  total_videos: number
  total_size_bytes: number
  videos: SelectedVideo[]
}

export interface UploadedVideo extends SelectedVideo {
  upload_id: string
  root_id: 'uploads'
  content_verified: boolean
  decoded_frames: number
}

export interface FailedUpload {
  filename: string
  error: string
}

export interface MultipleUploadResponse {
  status: 'completed' | 'partial_success' | 'failed'
  total_files: number
  successful_files: number
  failed_files: number
  uploaded: UploadedVideo[]
  failed: FailedUpload[]
}

export const SUPPORTED_VIDEO_EXTENSIONS = [
  '.mp4',
  '.mov',
  '.mkv',
  '.avi',
  '.webm',
] as const

export const UPLOAD_LIMITS = {
  maxFileSize: 20 * 1024 ** 3,
  maxFilesPerUpload: 500,
  maxRequestSize: 20 * 1024 ** 3 + 64 * 1024 ** 2,
  minFreeDiskSpace: 10 * 1024 ** 3,
} as const
