import { useEffect, useState } from 'react'
import {
  Folder, Film, HardDrive, ArrowUp,
  LoaderCircle, AlertCircle, Check,
} from 'lucide-react'
import { browseStorage, getStorageRoots } from '../services/api'
import { formatBytes, getParentPath } from '../utils/files'
import type {
  StorageRoot,
  StorageRootId,
  StorageEntry,
} from '../types/storage'

interface Props {
  rootId: StorageRootId
  selectedPaths: string[]
  onRootChange: (rootId: StorageRootId) => void
  onSelectionChange: (paths: string[]) => void
  disabled?: boolean
}

export default function StorageBrowser({
  rootId,
  selectedPaths,
  onRootChange,
  onSelectionChange,
  disabled = false,
}: Props) {
  const [roots, setRoots] = useState<StorageRoot[]>([])
  const [path, setPath] = useState('')
  const [entries, setEntries] = useState<StorageEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [rootsError, setRootsError] = useState('')

  useEffect(() => {
    let active = true

    getStorageRoots()
      .then(data => {
        if (active) setRoots(data.roots)
      })
      .catch(err => {
        if (active) setRootsError(err.message)
      })

    return () => { active = false }
  }, [])

  useEffect(() => {
    let active = true

    browseStorage(rootId, path)
      .then(data => {
        if (active) setEntries(data.entries)
      })
      .catch(err => {
        if (active) setError(err.message)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => { active = false }
  }, [rootId, path])

  function navigate(nextPath: string) {
    if (nextPath === path) return

    setLoading(true)
    setError('')
    setEntries([])
    setPath(nextPath)
  }

  function toggleSelection(entryPath: string) {
    if (selectedPaths.includes(entryPath)) {
      onSelectionChange(
        selectedPaths.filter(item => item !== entryPath)
      )
    } else if (selectedPaths.length < 500) {
      onSelectionChange([...selectedPaths, entryPath])
    }
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-studio-border bg-studio-surface">
      <div className="flex flex-wrap gap-3 border-b border-studio-border p-4">
        {roots.map(root => (
          <button
            key={root.id}
            type="button"
            disabled={disabled || !root.available}
            onClick={() => {
              if (root.id === rootId) return
              setLoading(true)
              setError('')
              setEntries([])
              setPath('')
              onSelectionChange([])
              onRootChange(root.id)
            }}
            className={`flex items-center gap-2 rounded-lg px-4 py-2 text-sm ${
              rootId === root.id
                ? 'bg-blue-600 text-white'
                : 'bg-studio-panel text-studio-muted'
            } disabled:opacity-40`}
          >
            <HardDrive size={17} />
            {root.name}
          </button>
        ))}
      </div>

      <div className="flex items-center gap-3 border-b border-studio-border p-4">
        <button
          type="button"
          disabled={!path || loading || disabled}
          onClick={() => navigate(getParentPath(path))}
          className="rounded-lg bg-studio-panel p-2 disabled:opacity-30"
          aria-label="Parent folder"
        >
          <ArrowUp size={18} />
        </button>

        <span className="break-all font-mono text-sm text-studio-muted">
          /{rootId}/{path}
        </span>
      </div>

      <div className="max-h-[420px] min-h-[220px] overflow-y-auto p-3">
        {loading && (
          <div className="flex items-center justify-center gap-3 py-16 text-studio-muted">
            <LoaderCircle className="animate-spin" />
            Loading storage...
          </div>
        )}

        {(error || rootsError) && (
          <div role="alert" className="flex items-center gap-3 p-4 text-red-400">
            <AlertCircle size={20} />
            {error || rootsError}
          </div>
        )}

        {!loading && !error && entries.length === 0 && (
          <p className="py-16 text-center text-studio-muted">
            No videos or folders found.
          </p>
        )}

        {!loading && !error && entries.map(entry => {
          const selected = selectedPaths.includes(entry.path)
          const isFolder = entry.type === 'directory'
          const Icon = isFolder ? Folder : Film

          return (
            <div
              key={entry.path}
              className={`mb-1 flex items-center gap-3 rounded-lg p-3 ${
                selected ? 'bg-blue-500/10' : 'hover:bg-studio-panel'
              }`}
            >
              <button
                type="button"
                disabled={disabled || (!selected && selectedPaths.length >= 500)}
                aria-label={`Select ${entry.name}`}
                aria-pressed={selected}
                onClick={() => toggleSelection(entry.path)}
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded border ${
                  selected
                    ? 'border-blue-500 bg-blue-600'
                    : 'border-studio-muted'
                }`}
              >
                {selected && <Check size={14} />}
              </button>

              <Icon
                size={22}
                className={isFolder ? 'shrink-0 text-amber-400' : 'shrink-0 text-blue-400'}
              />

              <button
                type="button"
                disabled={disabled}
                onClick={() => {
                  if (isFolder) navigate(entry.path)
                  else toggleSelection(entry.path)
                }}
                className="min-w-0 flex-1 break-all text-left text-sm"
              >
                {entry.name}
              </button>

              <span className="shrink-0 text-xs text-studio-muted">
                {entry.size_bytes === null
                  ? 'Folder'
                  : formatBytes(entry.size_bytes)}
              </span>
            </div>
          )
        })}
      </div>

      <div className="flex items-center justify-between border-t border-studio-border p-4">
        <span className="text-sm text-studio-muted">
          {selectedPaths.length} / 500 items selected
        </span>

        <button
          type="button"
          disabled={disabled || selectedPaths.length === 0}
          onClick={() => onSelectionChange([])}
          className="text-sm text-blue-400 disabled:opacity-30"
        >
          Clear selection
        </button>
      </div>
    </div>
  )
}
