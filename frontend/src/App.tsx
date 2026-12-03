import { useState } from 'react'
import WelcomeScreen from './components/WelcomeScreen'
import AnimatedBackground from './components/AnimatedBackground'
import { Film } from 'lucide-react'
import ModelSelection from './pages/ModelSelection'
import CategorySelection from './pages/CategorySelection'
import VideoSelection from './pages/VideoSelection'
import DatasetConfiguration from './pages/DatasetConfiguration'
import JobProgress from './pages/JobProgress'
import DatasetResults from './pages/DatasetResults'
import { createDatasetJob } from './services/api'
import type { DatasetJob } from './types/jobs'
import type { VideoSelectionRequest } from './types/storage'
import type { VideoSelectionResponse } from './types/storage'
import type { CategoryId } from './types/categories'
import type { ModelId } from './types/models'

function App() {
  const [welcomed, setWelcomed] = useState(false)
  const [selectedModel, setSelectedModel] = useState<ModelId | null>(null)
  const [selectedCategory, setSelectedCategory] = useState<CategoryId | null>(null)
  const [step, setStep] = useState(1)
  const [videoSelection, setVideoSelection] = useState<VideoSelectionResponse | null>(null)
  const [selectionRequest, setSelectionRequest] = useState<VideoSelectionRequest | null>(null)
  const [activeJobId, setActiveJobId] = useState<string | null>(null)
  const [finishedJob, setFinishedJob] = useState<DatasetJob | null>(null)
  const [starting, setStarting] = useState(false)
  const [startError, setStartError] = useState('')

  async function startDataset() {
    if (starting || !selectedModel || !selectedCategory || !selectionRequest) {
      return
    }

    setStarting(true)
    setStartError('')

    try {
      const job = await createDatasetJob({
        model_id: selectedModel,
        category: selectedCategory,
        root_id: selectionRequest.root_id,
        selected_paths: selectionRequest.selected_paths,
      })

      setActiveJobId(job.job_id)
      setStep(5)
    } catch (err) {
      setStartError(
        err instanceof Error ? err.message : 'Unable to start processing'
      )
    } finally {
      setStarting(false)
    }
  }

  function resetDataset() {
    setSelectedModel(null)
    setSelectedCategory(null)
    setVideoSelection(null)
    setSelectionRequest(null)
    setActiveJobId(null)
    setFinishedJob(null)
    setStartError('')
    setStep(1)
  }

  if (!welcomed) {
    return <WelcomeScreen onStart={() => setWelcomed(true)} />
  }

  return (
    <div className="studio-shell text-studio-text">
      <div className="studio-ambient" aria-hidden="true" />
      <AnimatedBackground selectedModel={selectedModel} />
      <header className="studio-glass sticky top-0 z-50">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-8 py-5">
          <div className="flex items-center gap-4">
            <div className="rounded-2xl bg-gradient-to-br from-blue-500 to-violet-700 p-3 shadow-lg shadow-blue-500/30">
              <Film size={26} />
            </div>
            <div>
              <h1 className="text-xl font-bold">
                AI Video Dataset Studio
              </h1>
              <p className="mt-1 text-xs text-studio-muted">
                Intelligent Video Dataset Preparation
              </p>
            </div>
          </div>
          <span className="rounded-lg border border-studio-border px-3 py-2 text-xs text-studio-muted">
            v0.1.0
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-8 py-12">
        <div key={step} className="studio-enter">
          {step === 1 && (
            <ModelSelection
              selected={selectedModel}
              onSelect={setSelectedModel}
              onContinue={() => setStep(2)}
            />
          )}

          {step === 2 && (
            <CategorySelection
              selected={selectedCategory}
              onSelect={setSelectedCategory}
              onBack={() => setStep(1)}
              onContinue={() => setStep(3)}
            />
          )}
          {step === 3 && (
            <VideoSelection
              onBack={() => setStep(2)}
              onContinue={(selection, request) => {
                setVideoSelection(selection)
                setSelectionRequest(request)
                setStartError('')
                setStep(4)
              }}
            />
          )}

          {step === 4 && videoSelection && selectedModel && selectedCategory && (
            <DatasetConfiguration
              modelId={selectedModel}
              category={selectedCategory}
              selection={videoSelection}
              onBack={() => setStep(3)}
              onStart={startDataset}
              starting={starting}
            />
          )}
          {step === 4 && startError && (
            <div
              role="alert"
              className="mt-5 rounded-xl border border-red-900 bg-red-950/30 p-5 text-red-400"
            >
              {startError}
            </div>
          )}

          {step === 5 && activeJobId && (
            <JobProgress
              key={activeJobId}
              jobId={activeJobId}
              onComplete={job => {
                setFinishedJob(job)
                setStep(6)
              }}
            />
          )}

          {step === 6 && finishedJob && (
            <DatasetResults
              job={finishedJob}
              onNewDataset={resetDataset}
            />
          )}
        </div>
      </main>
    </div>
  )
}

export default App
