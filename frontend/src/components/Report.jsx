import { useState } from 'react'
import './Report.css'

const RISK_CONFIG = {
  Low:    { color: 'var(--green)',  dim: 'var(--green-dim)',  label: 'Low risk' },
  Medium: { color: 'var(--yellow)', dim: 'var(--yellow-dim)', label: 'Medium risk' },
  High:   { color: 'var(--red)',    dim: 'var(--red-dim)',    label: 'High risk' },
}

const SEV_COLOR = {
  High:   { color: 'var(--red)',    bg: 'var(--red-dim)' },
  Medium: { color: 'var(--yellow)', bg: 'var(--yellow-dim)' },
  Low:    { color: 'var(--text-muted)', bg: 'var(--bg-raised)' },
}

export default function Report({ report, onReset }) {
  const [rawOpen, setRawOpen] = useState(false)
  const [mode, setMode] = useState('simple') // simple | technical
  const risk = RISK_CONFIG[report.metadata_risk_level] || RISK_CONFIG.Low

  const handleDownload = () => {
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `metacheck_${report.document_name?.replace(/\s/g,'_') || 'report'}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="report">
      {/* Top bar */}
      <div className="report-topbar">
        <button className="btn-back" onClick={onReset}>
          ← Analyze another file
        </button>
        <div className="report-actions">
          <button className="btn-action" onClick={handleDownload}>
            ↓ Download JSON
          </button>
          <div className="mode-toggle">
            <button className={mode === 'simple' ? 'active' : ''} onClick={() => setMode('simple')}>Simple</button>
            <button className={mode === 'technical' ? 'active' : ''} onClick={() => setMode('technical')}>Technical</button>
          </div>
        </div>
      </div>

      {/* Risk summary card */}
      <div className="risk-card" style={{ borderColor: risk.color, background: risk.dim }}>
        <div className="risk-left">
          <ScoreDial score={report.metadata_risk_score} risk={risk} />
        </div>
        <div className="risk-right">
          <div className="risk-badge" style={{ color: risk.color, borderColor: risk.color }}>
            {risk.label.toUpperCase()}
          </div>
          <p className="doc-name mono">{report.document_name}</p>
          <p className="risk-summary">{report.summary}</p>
        </div>
      </div>

      {/* Recommended action */}
      <div className="rec-box">
        <p className="rec-label">Recommended action</p>
        <p className="rec-text">{report.recommended_action}</p>
      </div>

      {/* Findings */}
      {report.findings?.length > 0 && (
        <section>
          <h2 className="section-title display">
            Findings
            <span className="section-count">{report.findings.length}</span>
          </h2>
          <div className="findings-list">
            {report.findings.map((f) => (
              <FindingCard key={f.id} finding={f} mode={mode} />
            ))}
          </div>
        </section>
      )}

      {report.findings?.length === 0 && (
        <div className="no-findings">
          <span style={{ fontSize: 28 }}>✓</span>
          <p>No metadata anomalies detected</p>
        </div>
      )}

      {/* Extracted metadata */}
      <section>
        <h2 className="section-title display">Extracted metadata</h2>
        <MetaTable meta={report.extracted_metadata} />
      </section>

      {/* Extraction errors */}
      {report.extraction_errors?.length > 0 && (
        <div className="warn-box">
          <p className="rec-label">Extraction warnings</p>
          {report.extraction_errors.map((e, i) => (
            <p key={i} className="mono" style={{ fontSize: 12, color: 'var(--yellow)' }}>{e}</p>
          ))}
        </div>
      )}

      {/* Raw metadata toggle */}
      {report.raw_metadata && (
        <section>
          <button className="raw-toggle" onClick={() => setRawOpen(v => !v)}>
            {rawOpen ? '▲' : '▼'} Raw metadata
          </button>
          {rawOpen && (
            <pre className="raw-block">
              {JSON.stringify(report.raw_metadata, null, 2)}
            </pre>
          )}
        </section>
      )}

      {/* Score breakdown */}
      {mode === 'technical' && report.score_breakdown?.length > 0 && (
        <section>
          <h2 className="section-title display">Score breakdown</h2>
          <div className="score-table">
            <div className="score-header">
              <span>Finding</span>
              <span>Severity</span>
              <span>Confidence</span>
              <span>Contribution</span>
            </div>
            {report.score_breakdown.map((row) => (
              <div className="score-row" key={row.finding_id}>
                <span className="mono" style={{ fontSize: 12 }}>{row.finding_id}</span>
                <SeverityBadge severity={row.severity} />
                <span>{(row.confidence * 100).toFixed(0)}%</span>
                <span className="mono" style={{ fontWeight: 500 }}>+{row.base_contribution.toFixed(1)}</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

function ScoreDial({ score, risk }) {
  const radius = 36
  const circ = 2 * Math.PI * radius
  const fill = (score / 100) * circ

  return (
    <div className="dial">
      <svg width="100" height="100" viewBox="0 0 100 100">
        <circle cx="50" cy="50" r={radius} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="7" />
        <circle
          cx="50" cy="50" r={radius}
          fill="none"
          stroke={risk.color}
          strokeWidth="7"
          strokeDasharray={`${fill} ${circ}`}
          strokeLinecap="round"
          transform="rotate(-90 50 50)"
          style={{ transition: 'stroke-dasharray 0.8s ease' }}
        />
        <text x="50" y="46" textAnchor="middle" fill={risk.color} fontSize="20" fontWeight="600" fontFamily="'IBM Plex Mono',monospace">{score}</text>
        <text x="50" y="60" textAnchor="middle" fill="rgba(255,255,255,0.35)" fontSize="10" fontFamily="'Inter',sans-serif">/100</text>
      </svg>
    </div>
  )
}

function FindingCard({ finding, mode }) {
  const [open, setOpen] = useState(false)
  const sev = SEV_COLOR[finding.severity] || SEV_COLOR.Low
  const pct = Math.round(finding.confidence * 100)

  return (
    <div className="finding-card" onClick={() => setOpen(v => !v)}>
      <div className="finding-header">
        <div className="finding-left">
          <SeverityBadge severity={finding.severity} />
          <span className="finding-title">{finding.title}</span>
        </div>
        <div className="finding-right">
          <ConfidenceBar pct={pct} color={sev.color} />
          <span className="chevron">{open ? '▲' : '▼'}</span>
        </div>
      </div>
      {open && (
        <div className="finding-body">
          <p className="finding-explanation">{finding.explanation}</p>
          {mode === 'technical' && finding.technical_detail && (
            <p className="mono finding-technical">{finding.technical_detail}</p>
          )}
          <div className="finding-meta-row">
            <span>Category: <strong>{finding.category}</strong></span>
            <span>Confidence: <strong>{pct}%</strong></span>
          </div>
        </div>
      )}
    </div>
  )
}

function SeverityBadge({ severity }) {
  const sev = SEV_COLOR[severity] || SEV_COLOR.Low
  return (
    <span
      className="sev-badge mono"
      style={{ color: sev.color, background: sev.bg }}
    >
      {severity}
    </span>
  )
}

function ConfidenceBar({ pct, color }) {
  return (
    <div className="conf-bar-wrap" title={`Confidence: ${pct}%`}>
      <div className="conf-bar-track">
        <div className="conf-bar-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="conf-label mono">{pct}%</span>
    </div>
  )
}

function MetaTable({ meta }) {
  if (!meta) return null
  const entries = Object.entries(meta).filter(([, v]) =>
    v !== null && v !== undefined && v !== '' && !['file_name', 'file_size_bytes', 'file_type'].includes(String(v))
  )
  const prioritized = [
    'created_date', 'modified_date', 'author', 'creator', 'producer',
    'title', 'subject', 'keywords', 'page_count', 'pdf_version',
    'is_encrypted', 'has_incremental_updates',
    ...entries.map(([k]) => k)
  ].filter((v, i, a) => a.indexOf(v) === i)

  const display = prioritized
    .map(k => [k, meta[k]])
    .filter(([, v]) => v !== null && v !== undefined && v !== '')

  return (
    <div className="meta-table">
      {display.map(([key, val]) => (
        <div className="meta-row" key={key}>
          <span className="meta-key mono">{key.replace(/_/g, ' ')}</span>
          <span className="meta-val">
            {typeof val === 'boolean' ? (val ? 'Yes' : 'No') :
             typeof val === 'object' ? JSON.stringify(val) :
             String(val)}
          </span>
        </div>
      ))}
    </div>
  )
}
