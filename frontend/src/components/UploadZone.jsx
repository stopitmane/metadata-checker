import { useState, useRef, useCallback } from 'react'
import './UploadZone.css'

const ACCEPTED = ['.pdf', '.jpg', '.jpeg', '.png', '.docx']
const ACCEPT_STR = ACCEPTED.join(',')

export default function UploadZone({ onFile }) {
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef(null)

  const handleDrop = useCallback((e) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files?.[0]
    if (file) onFile(file)
  }, [onFile])

  const handleDragOver = (e) => { e.preventDefault(); setDragging(true) }
  const handleDragLeave = () => setDragging(false)
  const handleChange = (e) => { const f = e.target.files?.[0]; if (f) onFile(f) }

  return (
    <div className="upload-page">
      <div className="upload-hero">
        <h1 className="display upload-title">Document Metadata<br />Mutation Checker</h1>
        <p className="upload-desc">
          Upload a document to extract its embedded metadata and identify suspicious patterns
          that may indicate post-creation editing or alteration.
        </p>
      </div>

      <div
        className={`drop-zone ${dragging ? 'dragging' : ''}`}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
        aria-label="Upload document for analysis"
      >
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPT_STR}
          onChange={handleChange}
          style={{ display: 'none' }}
        />
        <div className="drop-icon">
          <svg width="32" height="32" viewBox="0 0 32 32" fill="none">
            <path d="M16 4v16M16 4l-5 5M16 4l5 5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
            <path d="M6 22v2a2 2 0 002 2h16a2 2 0 002-2v-2" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
          </svg>
        </div>
        <p className="drop-main">Drop a file or click to browse</p>
        <p className="drop-sub mono">PDF · JPG · PNG · DOCX · up to 50 MB</p>
      </div>

      <div className="info-grid">
        <InfoCard icon="🔍" title="Metadata extraction" desc="Reads creation dates, authoring tools, producer fields, XMP streams, and more from your document." />
        <InfoCard icon="⚠️" title="Anomaly detection" desc="Applies rule-based checks for date inconsistencies, tool mismatches, structural anomalies, and missing fields." />
        <InfoCard icon="📊" title="Risk scoring" desc="Weighted scoring based on severity and confidence of each finding. Weak signals alone cannot produce a high-risk result." />
        <InfoCard icon="🔒" title="Privacy-first" desc="Files are processed in memory and immediately discarded. Nothing is stored or logged after analysis." />
      </div>
    </div>
  )
}

function InfoCard({ icon, title, desc }) {
  return (
    <div className="info-card">
      <span className="info-icon">{icon}</span>
      <p className="info-title">{title}</p>
      <p className="info-desc">{desc}</p>
    </div>
  )
}
