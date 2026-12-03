import { useState } from 'react'
import {
  HardDrive, Monitor, ArrowLeft, ArrowRight,
  LoaderCircle, AlertCircle, CheckCircle2,
} from 'lucide-react'
import StorageBrowser from '../components/StorageBrowser'
import LocalUpload from '../components/LocalUpload'
import { selectVideos } from '../services/api'
import { uploadVideos } from '../services/upload'
import { formatBytes } from '../utils/files'
import type { UploadProgress } from '../services/upload'
import type {
  StorageRootId,
  VideoSelectionResponse,
  FailedUpload,
  VideoSelectionRequest,
} from '../types/storage'

interface Props {
  onBack: () => void
  onContinue: (
    selection: VideoSelectionResponse,
    request: VideoSelectionRequest
  ) => void
}

export default function VideoSelection({
  onBack,
  onContinue,
}: Props) {
  const [mode, setMode] = useState<'storage' | 'local'>('storage')
  const [rootId, setRootId] = useState<StorageRootId>('datasets')
  const [selectedPaths, setSelectedPaths] = useState<string[]>([])
  const [files, setFiles] = useState<File[]>([])
  const [busy, setBusy] = useState(false)
  const [progress, setProgress] = useState<UploadProgress | null>(null)
  const [selection, setSelection] = useState<VideoSelectionResponse | null>(null)
  const [error, setError] = useState('')
  const [failed, setFailed] = useState<FailedUpload[]>([])

  function changeMode(next: 'storage' | 'local') {
    if (busy || next === mode) return
    setMode(next)
    setSelection(null)
    setError('')
    setFailed([])
  }

  async function validateStorage() {
    if (busy || !selectedPaths.length) return

    setBusy(true)
    setError('')
    setSelection(null)

    try {
      const result = await selectVideos({
        root_id: rootId,
        selected_paths: selectedPaths,
      })

      if (!result.total_videos) {
        throw new Error('No supported videos found.')
      }

      setSelection(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Selection failed')
    } finally {
      setBusy(false)
    }
  }

  async function handleUpload() {
    if (busy || !files.length) return

    setBusy(true)
    setError('')
    setFailed([])
    setProgress(null)
    setSelection(null)

    try {
      const result = await uploadVideos(files, setProgress)

      setFailed(result.failed)

      if (!result.uploaded.length) {
        throw new Error('No videos were successfully uploaded.')
      }

      setSelection({
        root_id: 'uploads',
        total_videos: result.uploaded.length,
        total_size_bytes: result.uploaded.reduce(
          (total, video) => total + video.size_bytes, 0
        ),
        videos: result.uploaded,
      })

      setFiles([])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section>
      <div className="mb-8">
        <p className="mb-3 text-sm font-semibold tracking-widest text-blue-400">
          STEP 03 / VIDEO SELECTION
        </p>

        <h2 className="text-3xl font-bold">
          Select your source videos
        </h2>

        <p className="mt-3 text-studio-muted">
          Upload videos from your computer or select existing videos from storage.
        </p>
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-2">
        {([
          {
            id: 'storage',
            icon: HardDrive,
            title: 'RunPod Storage',
            description: 'Browse existing videos and folders.',
          },
          {
            id: 'local',
            icon: Monitor,
            title: 'Local Upload',
            description: 'Upload videos from your computer.',
          },
        ] as const).map(({ id, icon: Icon, title, description }) => (
          <button
            key={id}
            type="button"
            disabled={busy}
            aria-pressed={mode === id}
            onClick={() => changeMode(id)}
            className={`rounded-xl border p-5 text-left ${
              mode === id
                ? 'border-blue-500 bg-blue-500/10'
                : 'border-studio-border bg-studio-surface'
            } disabled:opacity-50`}
          >
            <Icon size={26} className="mb-3 text-blue-400" />
            <h3 className="font-semibold">{title}</h3>
            <p className="mt-2 text-sm text-studio-muted">
              {description}
            </p>
          </button>
        ))}
      </div>

      {mode === 'storage' ? (
        <div className="space-y-4">
          <StorageBrowser
            rootId={rootId}
            selectedPaths={selectedPaths}
            disabled={busy}
            onRootChange={id => {
              setRootId(id)
              setSelection(null)
            }}
            onSelectionChange={paths => {
              setSelectedPaths(paths)
              setSelection(null)
              setError('')
            }}
          />

          <div className="flex justify-end">
            <button
              type="button"
              disabled={busy || !selectedPaths.length}
              onClick={validateStorage}
              className="flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 font-semibold disabled:opacity-40"
            >
              {busy && <LoaderCircle size={18} className="animate-spin" />}
              {busy ? 'Scanning videos...' : 'Confirm selection'}
            </button>
          </div>
        </div>
      ) : (
        <LocalUpload
          files={files}
          uploading={busy}
          progress={progress}
          onUpload={handleUpload}
          onFilesChange={next => {
            setFiles(next)
            setSelection(null)
            setError('')
            setFailed([])
          }}
        />
      )}

      {error && (
        <div role="alert" className="mt-5 flex items-center gap-3 rounded-xl border border-red-900 bg-red-950/30 p-4 text-red-400">
          <AlertCircle size={20} />
          {error}
        </div>
      )}

      {failed.length > 0 && (
        <div className="mt-5 rounded-xl border border-amber-900 bg-amber-950/20 p-5">
          <h3 className="font-semibold text-amber-400">
            {failed.length} uploads failed
          </h3>
          <div className="mt-3 max-h-48 overflow-y-auto">
            {failed.map((file, index) => (
              <p key={index} className="mb-2 break-all text-sm text-studio-muted">
                {file.filename}: {file.error}
              </p>
            ))}
          </div>
        </div>
      )}

      {selection && (
        <div className="mt-6 rounded-xl border border-green-900 bg-green-950/20 p-5">
          <div className="flex items-center gap-3 text-green-400">
            <CheckCircle2 size={24} />
            <h3 className="font-semibold">Source videos ready</h3>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-4">
            <div>
              <p className="text-2xl font-bold">
                {selection.total_videos}
              </p>
              <p className="text-sm text-studio-muted">Selected videos</p>
            </div>

            <div>
              <p className="text-2xl font-bold">
                {formatBytes(selection.total_size_bytes)}
              </p>
              <p className="text-sm text-studio-muted">Total source size</p>
            </div>
          </div>
        </div>
      )}

      <div className="mt-8 flex justify-between">
        <button
          type="button"
          disabled={busy}
          onClick={onBack}
          className="flex items-center gap-3 rounded-xl border border-studio-border px-6 py-3 font-semibold disabled:opacity-40"
        >
          <ArrowLeft size={19} />
          Back
        </button>

        <button
          type="button"
          disabled={busy || !selection}
          onClick={() => {
            if (selection) {
              const request: VideoSelectionRequest = {
                root_id: selection.root_id,
                selected_paths: mode === 'storage'
                  ? [...selectedPaths]
                  : selection.videos.map(video => video.path),
              }

              onContinue(selection, request)
            }
          }}
          className="flex items-center gap-3 rounded-xl bg-blue-600 px-6 py-3 font-semibold text-white disabled:opacity-40"
        >
          Continue
          <ArrowRight size={19} />
        </button>
      </div>
    </section>
  )
}
