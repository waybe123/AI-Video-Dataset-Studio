import { useEffect, useState } from 'react'
import {
  ArrowLeft, Play, LoaderCircle, AlertCircle,
  CheckCircle2, Settings2, Film, HardDrive,
} from 'lucide-react'
import { getModelProfile } from '../services/api'
import { formatBytes } from '../utils/files'
import type { ModelId, VideoModelProfile } from '../types/models'
import type { CategoryId } from '../types/categories'
import type { VideoSelectionResponse } from '../types/storage'

interface Props {
  modelId: ModelId
  category: CategoryId
  selection: VideoSelectionResponse
  onBack: () => void
  onStart: () => void
  starting?: boolean
}

const processingFeatures = [
  'Video integrity and format validation',
  'Advanced video normalization',
  'Automatic scene detection',
  'Model-specific clip planning',
  'Aspect-ratio preserving smart crop',
  'Video quality analysis',
  'Duplicate and temporal overlap detection',
  'AI-generated English captions',
  'Automatic hardware optimization',
  'Dataset packaging and ZIP export',
]

export default function DatasetConfiguration({
  modelId,
  category,
  selection,
  onBack,
  onStart,
  starting = false,
}: Props) {
  const [profile, setProfile] = useState<VideoModelProfile | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    getModelProfile(modelId)
      .then(data => {
        if (active) setProfile(data.profile)
      })
      .catch(err => {
        if (active) setError(err.message)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => { active = false }
  }, [modelId])

  return (
    <section>
      <div className="mb-8">
        <p className="mb-3 text-sm font-semibold tracking-widest text-blue-400">
          STEP 04 / DATASET CONFIGURATION
        </p>

        <h2 className="text-3xl font-bold">
          Review your dataset configuration
        </h2>

        <p className="mt-3 text-studio-muted">
          Review the automatically selected processing settings before starting.
        </p>
      </div>

      {loading && (
        <div className="flex items-center gap-3 py-12 text-studio-muted">
          <LoaderCircle className="animate-spin" />
          Loading model configuration...
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-xl border border-red-900 bg-red-950/30 p-5 text-red-400">
          {error}
        </div>
      )}

      {profile && !loading && !error && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: 'Target model', value: profile.name, icon: Settings2 },
              { label: 'Category', value: category, icon: Film },
              { label: 'Source videos', value: selection.total_videos, icon: Film },
              { label: 'Source size', value: formatBytes(selection.total_size_bytes), icon: HardDrive },
            ].map(({ label, value, icon: Icon }) => (
              <div
                key={label}
                className="rounded-xl border border-studio-border bg-studio-surface p-5"
              >
                <Icon size={22} className="mb-4 text-blue-400" />
                <p className="text-sm text-studio-muted">{label}</p>
                <p className="mt-2 text-lg font-bold capitalize">{value}</p>
              </div>
            ))}
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-studio-border bg-studio-surface p-6">
              <h3 className="mb-6 text-xl font-semibold">
                Model processing profile
              </h3>

              <dl className="space-y-4">
                {[
                  ['Model variant', profile.variant ?? profile.name],
                  ['Training framework', profile.trainer],
                  ['Target FPS', `${profile.fps} FPS`],
                  ['Frame buckets', profile.frame_buckets.join(', ')],
                  ['Clip durations', profile.frame_buckets.map(
                    frames => `${(frames / profile.fps).toFixed(2)}s`
                  ).join(', ')],
                  ['Video format', profile.video_format.toUpperCase()],
                  ['Video codec', profile.codec.toUpperCase()],
                  ['Caption format', profile.caption_format.toUpperCase()],
                  ['Caption language', profile.caption_language === 'en' ? 'English' : profile.caption_language],
                  ['Audio', profile.keep_audio ? 'Preserved' : 'Removed'],
                  ['Dataset configuration', profile.dataset_config ?? 'See export instructions'],
                ].map(([label, value]) => (
                  <div key={label} className="flex flex-wrap justify-between gap-2 border-b border-studio-border pb-3 text-sm">
                    <dt className="text-studio-muted">{label}</dt>
                    <dd className="font-medium">{value}</dd>
                  </div>
                ))}
              </dl>

              <h4 className="mb-3 mt-6 font-semibold">
                Target resolutions
              </h4>

              <div className="grid gap-3 sm:grid-cols-3">
                {Object.entries(profile.resolutions).map(([orientation, size]) => (
                  <div key={orientation} className="rounded-lg bg-studio-panel p-3">
                    <p className="text-xs capitalize text-studio-muted">
                      {orientation}
                    </p>
                    <p className="mt-1 font-semibold">
                      {size[0]} × {size[1]}
                    </p>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-studio-border bg-studio-surface p-6">
              <h3 className="mb-6 text-xl font-semibold">
                Automatic processing pipeline
              </h3>

              <div className="space-y-4">
                {processingFeatures.map(feature => (
                  <div key={feature} className="flex items-center gap-3">
                    <CheckCircle2 size={19} className="shrink-0 text-green-400" />
                    <span className="text-sm">{feature}</span>
                  </div>
                ))}
              </div>

              <div className="mt-6 rounded-xl bg-studio-panel p-4 text-sm leading-relaxed text-studio-muted">
                Processing settings are applied automatically.
                Quality and duplicate review flags may be retained in the exported dataset.
              </div>
            </div>
          </div>

          {!profile.training_verified && (
            <div className="flex items-start gap-3 rounded-xl border border-amber-900 bg-amber-950/20 p-5">
              <AlertCircle size={22} className="shrink-0 text-amber-400" />
              <div>
                <h3 className="font-semibold text-amber-400">
                  Training validation pending
                </h3>
                <p className="mt-2 text-sm text-studio-muted">
                  Dataset preparation is supported, but end-to-end
                  training compatibility has not yet been verified.
                </p>
              </div>
            </div>
          )}

          {profile.embedding_required && (
            <div className="rounded-xl border border-amber-900 bg-amber-950/20 p-5">
              <h3 className="font-semibold text-amber-400">
                Additional embedding preparation required
              </h3>
              <p className="mt-2 text-sm text-studio-muted">
                This model requires an additional embedding generation
                step before training. Instructions will be included
                in the exported dataset.
              </p>
            </div>
          )}
        </div>
      )}

      <div className="mt-8 flex justify-between">
        <button
          type="button"
          disabled={starting}
          onClick={onBack}
          className="flex items-center gap-3 rounded-xl border border-studio-border px-6 py-3 font-semibold disabled:opacity-40"
        >
          <ArrowLeft size={19} />
          Back
        </button>

        <button
          type="button"
          disabled={loading || !!error || !profile || starting || !selection.total_videos}
          onClick={onStart}
          className="flex items-center gap-3 rounded-xl bg-blue-600 px-6 py-3 font-semibold text-white disabled:opacity-40"
        >
          {starting
            ? <LoaderCircle size={19} className="animate-spin" />
            : <Play size={19} />}
          {starting ? 'Starting...' : 'Start processing'}
        </button>
      </div>
    </section>
  )
}
