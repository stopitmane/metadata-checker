import './Header.css'

export default function Header() {
  return (
    <header className="header">
      <div className="header-inner">
        <div className="logo">
          <svg width="26" height="26" viewBox="0 0 26 26" fill="none">
            <rect width="26" height="26" rx="6" fill="#a78bfa" fillOpacity="0.15"/>
            <path d="M7 8h8M7 12h6M7 16h4" stroke="#a78bfa" strokeWidth="1.5" strokeLinecap="round"/>
            <circle cx="19" cy="8" r="2.5" stroke="#a78bfa" strokeWidth="1.5"/>
            <path d="M19 11v5l2 2" stroke="#a78bfa" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
          <span className="logo-text display">MetaCheck</span>
        </div>
        <span className="header-badge mono">v1.0</span>
      </div>
    </header>
  )
}
