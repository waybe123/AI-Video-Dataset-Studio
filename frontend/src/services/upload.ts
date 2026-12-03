import { ApiError } from './api'
import { UPLOAD_LIMITS } from '../types/storage'
import type { MultipleUploadResponse } from '../types/storage'

export interface UploadProgress {
  loaded: number
  total: number
  percent: number
  stage: 'uploading' | 'validating'
}

export function uploadVideos(
  files: File[],
  onProgress: (progress: UploadProgress) => void,
): Promise<MultipleUploadResponse> {
  return new Promise((resolve, reject) => {
    if (!files.length) {
      reject(new Error('No videos selected'))
      return
    }

    if (files.length > UPLOAD_LIMITS.maxFilesPerUpload) {
      reject(new Error('Maximum 500 files per upload'))
      return
    }

    if (files.some(file =>
      file.size === 0 ||
      file.size > UPLOAD_LIMITS.maxFileSize
    )) {
      reject(new Error('Invalid file size or file exceeds 20 GiB'))
      return
    }

    const totalSize = files.reduce(
      (total, file) => total + file.size, 0
    )

    if (totalSize > UPLOAD_LIMITS.maxFileSize) {
      reject(new Error('Total upload size exceeds 20 GiB'))
      return
    }

    const form = new FormData()

    for (const file of files) {
      form.append('files', file, file.name)
    }

    const xhr = new XMLHttpRequest()

    xhr.open('POST', '/api/uploads/videos')
    xhr.setRequestHeader('X-Dataset-Studio', '1')
    xhr.setRequestHeader('Accept', 'application/json')

    xhr.upload.onprogress = event => {
      if (event.lengthComputable) {
        onProgress({
          loaded: event.loaded,
          total: event.total,
          percent: Math.min(
            100,
            Math.round(event.loaded / event.total * 100)
          ),
          stage: 'uploading',
        })
      }
    }

    xhr.upload.onload = () => {
      onProgress({
        loaded: totalSize,
        total: totalSize,
        percent: 100,
        stage: 'validating',
      })
    }

    xhr.onload = () => {
      try {
        const data = JSON.parse(xhr.responseText)

        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(data as MultipleUploadResponse)
        } else {
          reject(new ApiError(
            typeof data.detail === 'string'
              ? data.detail
              : `Upload failed (${xhr.status})`,
            xhr.status,
          ))
        }
      } catch {
        reject(new ApiError(
          'Invalid server response',
          xhr.status,
        ))
      }
    }

    xhr.onerror = () => {
      reject(new Error('Network connection failed'))
    }

    xhr.onabort = () => {
      reject(new Error('Upload interrupted'))
    }

    xhr.send(form)
  })
}
