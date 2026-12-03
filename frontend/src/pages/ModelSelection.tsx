import { useEffect, useState } from 'react'
import { Check, ArrowRight, LoaderCircle, AlertCircle } from 'lucide-react'
import { getModels } from '../services/api'
import type { ModelId, VideoModel } from '../types/models'


import wanImage from '../assets/models/wan22.webp'
import hunyuanImage from '../assets/models/hunyuan15.webp'
import ltxImage from '../assets/models/ltx_video.webp'
import cogImage from '../assets/models/cogvideox.webp'
import mochiImage from '../assets/models/mochi1.webp'

const modelImages: Record<ModelId, string> = {
  wan22: wanImage,
  hunyuan15: hunyuanImage,
  ltx_video: ltxImage,
  cogvideox: cogImage,
  mochi1: mochiImage,
}

interface Props {
  selected: ModelId | null
  onSelect: (id: ModelId) => void
  onContinue: () => void
}

export default function ModelSelection({
  selected,
  onSelect,
  onContinue,
}: Props) {
  const [models, setModels] = useState<VideoModel[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    getModels()
      .then(data => {
        if (active) setModels(data.models)
      })
      .catch(err => {
        if (active) setError(err.message)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  return (
    <section>
      <div className="mb-10">
        <p className="mb-3 text-xs font-semibold tracking-[.35em] text-blue-300">
          STEP 01
        </p>
        <h2 className="studio-gradient-text text-4xl font-bold md:text-5xl">
          Select your video model
        </h2>
      </div>

      {loading && (
        <div className="flex items-center gap-3 py-12 text-studio-muted">
          <LoaderCircle className="animate-spin" />
          Loading video models...
        </div>
      )}

      {error && (
        <div role="alert" className="flex items-center gap-3 rounded-xl border border-red-900 bg-red-950/30 p-5 text-red-400">
          <AlertCircle size={22} />
          {error}
        </div>
      )}

      <div className="model-grid">
        {models.map((model, index) => {
          const isSelected = selected === model.id

          return (
            <button
              key={model.id}
              type="button"
              aria-pressed={isSelected}
              onClick={() => onSelect(model.id)}
              className={`model-card ${isSelected ? 'model-card-selected' : ''}`}
              style={{ animationDelay: `${index * 100}ms` }}
            >
              <div
                className="model-card-image"
                style={{ backgroundImage: `url("${modelImages[model.id]}")` }}
              />

              <div className="model-card-overlay" />

              <div className="model-card-number">
                {String(index + 1).padStart(2, '0')}
              </div>

              {isSelected && (
                <div className="model-card-check">
                  <Check size={20} />
                </div>
              )}

              <div className="model-card-content">
                <h3>{model.name}</h3>
                <p>{model.developer}</p>
              </div>
            </button>
          )
        })}
      </div>

      <div className="mt-8 flex justify-end">
        <button
          type="button"
          disabled={loading || !!error || !models.some(m => m.id === selected)}
          onClick={onContinue}
          className="flex items-center gap-3 rounded-xl bg-blue-600 px-6 py-3 font-semibold text-white transition-colors hover:bg-blue-500 disabled:opacity-40"
        >
          Continue
          <ArrowRight size={19} />
        </button>
      </div>
    </section>
  )
}
