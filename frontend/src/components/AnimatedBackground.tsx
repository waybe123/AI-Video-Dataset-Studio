import { useEffect, useState } from 'react'

import background1 from '../assets/backgrounds/background-01.webp'
import background2 from '../assets/backgrounds/background-02.webp'
import background3 from '../assets/backgrounds/background-03.webp'
import background4 from '../assets/backgrounds/background-04.webp'
import background5 from '../assets/backgrounds/background-05.webp'
import background6 from '../assets/backgrounds/background-06.webp'

import type { ModelId } from '../types/models'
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

const backgrounds = [
  background1,
  background2,
  background3,
  background4,
  background5,
  background6,
]

interface Props {
  selectedModel?: ModelId | null
}

export default function AnimatedBackground({ selectedModel = null }: Props) {
  const [activeIndex, setActiveIndex] = useState(0)

  useEffect(() => {
    [...backgrounds, ...Object.values(modelImages)].forEach(src => {
      const image = new Image()
      image.src = src
    })

    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      return
    }

    if (selectedModel) return

    const timer = window.setInterval(() => {
      setActiveIndex(current => (current + 1) % backgrounds.length)
    }, 10000)

    return () => window.clearInterval(timer)
  }, [selectedModel])

  return (
    <div className="cinematic-background" aria-hidden="true">
      {backgrounds.map((src, index) => (
        <div
          key={src}
          className={`cinematic-slide ${!selectedModel && index === activeIndex ? 'is-active' : ''}`}
          style={{ backgroundImage: `url("${src}")` }}
        />
      ))}
      {Object.entries(modelImages).map(([id, src]) => (
        <div
          key={id}
          className={`cinematic-slide ${selectedModel === id ? 'is-active' : ''}`}
          style={{ backgroundImage: `url("${src}")` }}
        />
      ))}
      <div className="cinematic-overlay" />
    </div>
  )
}
