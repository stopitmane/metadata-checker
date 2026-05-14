import { useState, useCallback } from 'react'
import UploadZone from './components/UploadZone'
import Report from './components/Report'
import Header from './components/Header'
import './App.css'

const API_BASE = import.meta.env.VITE_API_URL || ''

export default function App() {
  const [state, setState] = useState('idle') // idle | loading | done | error
  const [report, setReport] = useState(null)
  const [error, setError] = useState(null)
  const [fileName, setFileName] = useState(null)

  const handleFile = useCallback(async (file) => {
    setFileName(file.name)
    setState('loading')
    setError(null)
    setReport(null)

    const form = new FormData()
    form.append('file', file)

    try {
      const res = await fetch(`${API_BASE}/analyze`, { method: 'POST', body: form })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || `Server error ${res.status}`)
      setReport(data)
      setState('done')
    } catch (err) {
      setError(err.message)
      setState('error')
    }
  }, [])

  const reset = () => {
    setState('idle')
    setReport(null)
    setError(null)
    setFileName(null)
  }

  return (
    <div className="app">
      <Header />
      <main className="main">
        {state === 'idle' && <UploadZone onFile={handleFile} />}
        {state === 'loading' && <LoadingState fileName={fileName} />}
        {state === 'error' && <ErrorState message={error} onReset={reset} />}
        {state === 'done' && report && <Report report={report} onReset={reset} />}
      </main>
      <footer className="footer">
        <span className="mono" style={{ color: 'var(--text-muted)', fontSize: 12 }}>
          MetaCheck v1.0 — Metadata signals are indicators, not proof of tampering
        </span>
      </footer>
    </div>
  )
}

function LoadingState({ fileName }) {
  return (
    <div className="state-container">
      <div className="loading-spinner" />
      <p className="state-title">Analyzing document</p>
      <p className="state-sub mono">{fileName}</p>
      <p style={{ color: 'var(--text-muted)', fontSize: 13, marginTop: 8 }}>
        Extracting metadata and running checks…
      </p>
    </div>
  )
}

function ErrorState({ message, onReset }) {
  return (
    <div className="state-container">
      <div className="error-icon">✕</div>
      <p className="state-title">Analysis failed</p>
      <p className="state-sub" style={{ color: 'var(--red)' }}>{message}</p>
      <button className="btn-reset" onClick={onReset}>Try another file</button>
    </div>
  )
}
