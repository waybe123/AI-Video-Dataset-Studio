import { useEffect, useState } from 'react'
import { ArrowRight } from 'lucide-react'

interface WelcomeScreenProps {
  onStart: () => void
}

export default function WelcomeScreen({ onStart }: WelcomeScreenProps) {
  const [ready, setReady] = useState(false)
  const [leaving, setLeaving] = useState(false)

  useEffect(() => {
    const timer = window.setTimeout(() => setReady(true), 3000)
    return () => window.clearTimeout(timer)
  }, [])

  useEffect(() => {
    if (!leaving) return
    const timer = window.setTimeout(onStart, 700)
    return () => window.clearTimeout(timer)
  }, [leaving, onStart])

  return (
    <div className={`welcome-screen ${leaving ? 'welcome-leaving' : ''}`}>
      <div className="welcome-glow" />

      <div className="welcome-content">
        <p className="welcome-eyebrow">WELCOME TO</p>

        <h1 className="welcome-title">
          AI VIDEO
          <span>DATASET STUDIO</span>
        </h1>

        <div className="welcome-action">
          {!ready ? (
            <div className="welcome-loading" role="status"
                 aria-label="Welcome animation">
              <div className="welcome-loading-light" />
            </div>
          ) : (
            <button
              className="welcome-start"
              disabled={leaving}
              onClick={() => setLeaving(true)}
            >
              START <ArrowRight size={18} />
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
