import { SUPPORTED_VIDEO_EXTENSIONS } from '../types/storage'

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return 'Unknown'
  if (bytes === 0) return '0 B'

  const units = ['B', 'KiB', 'MiB', 'GiB', 'TiB']
  const index = Math.min(
    Math.max(0, Math.floor(Math.log(bytes) / Math.log(1024))),
    units.length - 1,
  )

  const value = bytes / 1024 ** index

  return `${value.toFixed(index === 0 ? 0 : 2)} ${units[index]}`
}

export function isSupportedVideo(filename: string): boolean {
  const lower = filename.toLowerCase()

  return SUPPORTED_VIDEO_EXTENSIONS.some(
    extension => lower.endsWith(extension),
  )
}

export function getParentPath(path: string): string {
  if (!path || path === '.') return ''

  return path
    .split('/')
    .filter(Boolean)
    .slice(0, -1)
    .join('/')
}

export function getTotalFileSize(files: File[]): number {
  return files.reduce((total, file) => total + file.size, 0)
}
