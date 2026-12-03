import { useRef, useState } from 'react'
import {
  UploadCloud, FolderOpen, Film, X,
  AlertCircle, LoaderCircle,
} from 'lucide-react'
import {
  formatBytes,
  isSupportedVideo,
  getTotalFileSize,
} from '../utils/files'
import { UPLOAD_LIMITS } from '../types/storage'
import type { UploadProgress } from '../services/upload'

interface Props {
  files: File[]
  onFilesChange: (files: File[]) => void
  onUpload: () => void
  uploading: boolean
  progress: UploadProgress | null
}

export default function LocalUpload({
  files,
  onFilesChange,
  onUpload,
  uploading,
  progress,
}: Props) {
  const fileInput = useRef<HTMLInputElement>(null)
  const folderInput = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [error, setError] = useState('')

  function addFiles(incoming: File[]) {
    if (uploading) return

    setError('')

    const supported = incoming.filter(
      file => isSupportedVideo(file.name)
    )

    const valid = supported.filter(
      file => file.size > 0 &&
        file.size <= UPLOAD_LIMITS.maxFileSize
    )

    const combined = new Map<string, File>()

    for (const file of [...files, ...valid]) {
      const key = JSON.stringify([
        file.webkitRelativePath || file.name,
        file.size,
        file.lastModified,
      ])

      combined.set(key, file)
    }

    const next = Array.from(combined.values())

    if (next.length > UPLOAD_LIMITS.maxFilesPerUpload) {
      setError('Maximum 500 files per upload.')
      return
    }

    if (getTotalFileSize(next) > UPLOAD_LIMITS.maxFileSize) {
      setError('Total upload size exceeds 20 GiB.')
      return
    }

    if (valid.length !== incoming.length) {
      setError(
        `${incoming.length - valid.length} unsupported or invalid files skipped.`
      )
    }

    onFilesChange(next)
  }

  return (
    <div className="space-y-5">
      <input
        ref={fileInput}
        type="file"
        multiple
        accept=".mp4,.mov,.mkv,.avi,.webm"
        className="hidden"
        disabled={uploading}
        onChange={event => {
          addFiles(Array.from(event.target.files ?? []))
          event.target.value = ''
        }}
      />

      <input
        ref={folderInput}
        type="file"
        multiple
        webkitdirectory=""
        className="hidden"
        disabled={uploading}
        onChange={event => {
          addFiles(Array.from(event.target.files ?? []))
          event.target.value = ''
        }}
      />

      <div
        onDragOver={event => {
          event.preventDefault()
          if (!uploading) setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={event => {
          event.preventDefault()
          setDragging(false)
          addFiles(Array.from(event.dataTransfer.files))
        }}
        className={`rounded-2xl border-2 border-dashed p-10 text-center transition-colors ${
          dragging
            ? 'border-blue-500 bg-blue-500/10'
            : 'border-studio-border bg-studio-surface'
        }`}
      >
        <UploadCloud
          size={44}
          className="mx-auto mb-4 text-blue-400"
        />

        <h3 className="text-xl font-semibold">
          Drop your videos here
        </h3>

        <p className="mt-2 text-sm text-studio-muted">
          MP4, MOV, MKV, AVI and WEBM
        </p>

        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <button
            type="button"
            disabled={uploading}
            onClick={() => fileInput.current?.click()}
            className="flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 font-semibold disabled:opacity-40"
          >
            <Film size={18} />
            Select videos
          </button>

          <button
            type="button"
            disabled={uploading}
            onClick={() => folderInput.current?.click()}
            className="flex items-center gap-2 rounded-xl border border-studio-border bg-studio-panel px-5 py-3 font-semibold disabled:opacity-40"
          >
            <FolderOpen size={18} />
            Select folder
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="flex items-center gap-3 rounded-xl border border-amber-900 bg-amber-950/20 p-4 text-amber-400">
          <AlertCircle size={20} />
          {error}
        </div>
      )}

      {files.length > 0 && (
        <div className="overflow-hidden rounded-2xl border border-studio-border bg-studio-surface">
          <div className="flex items-center justify-between border-b border-studio-border p-4">
            <span className="font-semibold">
              {files.length} videos selected
            </span>
            <span className="text-sm text-studio-muted">
              {formatBytes(getTotalFileSize(files))}
            </span>
          </div>

          <div className="max-h-72 overflow-y-auto p-3">
            {files.map((file, index) => (
              <div
                key={index}
                className="flex items-center gap-3 rounded-lg p-3 hover:bg-studio-panel"
              >
                <Film size={20} className="shrink-0 text-blue-400" />

                <span className="min-w-0 flex-1 break-all text-sm">
                  {file.webkitRelativePath || file.name}
                </span>

                <span className="shrink-0 text-xs text-studio-muted">
                  {formatBytes(file.size)}
                </span>

                <button
                  type="button"
                  disabled={uploading}
                  aria-label={`Remove ${file.name}`}
                  onClick={() => onFilesChange(
                    files.filter((_, i) => i !== index)
                  )}
                  className="text-studio-muted hover:text-red-400 disabled:opacity-30"
                >
                  <X size={18} />
                </button>
              </div>
            ))}
          </div>

          <div className="flex justify-end border-t border-studio-border p-4">
            <button
              type="button"
              disabled={uploading}
              onClick={() => onFilesChange([])}
              className="text-sm text-red-400 disabled:opacity-30"
            >
              Clear all
            </button>
          </div>
        </div>
      )}

      {uploading && (
        <div className="rounded-xl border border-studio-border bg-studio-surface p-5">
          <div className="mb-3 flex items-center justify-between">
            <span className="flex items-center gap-2 text-sm">
              <LoaderCircle size={18} className="animate-spin text-blue-400" />
              {progress?.stage === 'validating'
                ? 'Validating video integrity...'
                : 'Uploading videos...'}
            </span>
            <span className="text-sm text-blue-400">
              {progress?.percent ?? 0}%
            </span>
          </div>

          <div className="h-2 overflow-hidden rounded-full bg-studio-panel">
            <div
              className="h-full rounded-full bg-blue-500 transition-all"
              style={{ width: `${progress?.percent ?? 0}%` }}
            />
          </div>
        </div>
      )}

      <div className="flex justify-end">
        <button
          type="button"
          disabled={uploading || files.length === 0}
          onClick={onUpload}
          className="flex items-center gap-2 rounded-xl bg-blue-600 px-6 py-3 font-semibold disabled:opacity-40"
        >
          <UploadCloud size={20} />
          {uploading ? 'Processing upload...' : 'Upload videos'}
        </button>
      </div>
    </div>
  )
}
