import { useEffect, useState } from 'react'
import {
  Check, ArrowLeft, ArrowRight,
  LoaderCircle, AlertCircle,
} from 'lucide-react'
import { getCategories } from '../services/api'
import type {
  CategoryId,
  VideoCategory,
} from '../types/categories'

import automotiveImage from '../assets/categories/automotive.webp'
import aviationImage from '../assets/categories/aviation.webp'
import marineImage from '../assets/categories/marine.webp'
import architectureImage from '../assets/categories/architecture.webp'
import natureImage from '../assets/categories/nature.webp'

const categoryImages: Record<CategoryId, string> = {
  automotive: automotiveImage,
  aviation: aviationImage,
  marine: marineImage,
  architecture: architectureImage,
  nature: natureImage,
}

interface Props {
  selected: CategoryId | null
  onSelect: (id: CategoryId) => void
  onBack: () => void
  onContinue: () => void
}

export default function CategorySelection({
  selected,
  onSelect,
  onBack,
  onContinue,
}: Props) {
  const [categories, setCategories] = useState<VideoCategory[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    getCategories()
      .then(data => {
        if (active) setCategories(data.categories)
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
          STEP 02
        </p>
        <h2 className="studio-gradient-text text-4xl font-bold md:text-5xl">
          Select your dataset category
        </h2>
      </div>

      {loading && (
        <div className="flex items-center gap-3 py-12 text-studio-muted">
          <LoaderCircle className="animate-spin" />
          Loading categories...
        </div>
      )}

      {error && (
        <div role="alert" className="flex items-center gap-3 rounded-xl border border-red-900 bg-red-950/30 p-5 text-red-400">
          <AlertCircle size={22} />
          {error}
        </div>
      )}

      <div className="model-grid">
        {categories.map((category, index) => {
          const isSelected = selected === category.id

          return (
            <button
              key={category.id}
              type="button"
              aria-pressed={isSelected}
              onClick={() => onSelect(category.id)}
              className={`model-card ${isSelected ? 'model-card-selected' : ''}`}
              style={{ animationDelay: `${index * 100}ms` }}
            >
              <div
                className="model-card-image"
                style={{ backgroundImage: `url("${categoryImages[category.id]}")` }}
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
                <h3>{category.name}</h3>
              </div>
            </button>
          )
        })}
      </div>

      <div className="mt-8 flex justify-between">
        <button
          type="button"
          onClick={onBack}
          className="flex items-center gap-3 rounded-xl border border-studio-border px-6 py-3 font-semibold hover:bg-studio-panel"
        >
          <ArrowLeft size={19} />
          Back
        </button>

        <button
          type="button"
          disabled={loading || !!error || !categories.some(c => c.id === selected)}
          onClick={onContinue}
          className="flex items-center gap-3 rounded-xl bg-blue-600 px-6 py-3 font-semibold text-white hover:bg-blue-500 disabled:opacity-40"
        >
          Continue
          <ArrowRight size={19} />
        </button>
      </div>
    </section>
  )
}
