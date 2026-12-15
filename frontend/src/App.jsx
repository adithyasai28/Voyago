import { useState } from 'react'
import ScoreTab from './components/ScoreTab'
import CountryPicker from './components/CountryPicker'
import { triggerIngest } from './api'
import './App.css'

const TABS = [
  { id: 'llm',   label: '🤖 AI Scored',  mode: 'llm'   },
  { id: 'rules', label: '📐 Rule Based', mode: 'rules' },
]

export default function App() {
  const [activeTab,      setActiveTab]      = useState('llm')
  const [ingesting,      setIngesting]      = useState(false)
  const [ingestMsg,      setIngestMsg]      = useState('')
  const [showPicker,     setShowPicker]     = useState(false)

  // Open the country picker instead of immediately ingesting
  const handleRefreshClick = () => {
    if (ingesting) return
    setShowPicker(true)
  }

  // User confirmed country selection → start pipeline
  const handlePickerConfirm = async (selectedCountries) => {
    setShowPicker(false)
    setIngesting(true)
    setIngestMsg('')
    try {
      const res = await triggerIngest(selectedCountries)
      const label = res.countries === 'all' ? 'all destinations' : res.countries
      setIngestMsg(`🚀 Searching ${label}…`)
    } catch (e) {
      setIngestMsg(`Error: ${e.message}`)
    } finally {
      setIngesting(false)
      setTimeout(() => setIngestMsg(''), 6000)
    }
  }

  return (
    <div className="app">
      {/* Country picker modal */}
      {showPicker && (
        <CountryPicker
          onConfirm={handlePickerConfirm}
          onCancel={() => setShowPicker(false)}
        />
      )}

      {/* Header */}
      <header className="app-header">
        <div className="header-inner">
          <div className="brand">
            <span className="brand-icon">✈️</span>
            <div>
              <h1 className="brand-name">FlightDeals</h1>
              <span className="brand-sub">6 Indian airports · Updated daily</span>
            </div>
          </div>

          <div className="header-actions">
            {ingestMsg && <span className="ingest-msg">{ingestMsg}</span>}
            <button
              id="btn-ingest"
              className="btn-ingest"
              onClick={handleRefreshClick}
              disabled={ingesting}
              aria-label="Choose destinations and refresh deals"
            >
              {ingesting ? '⏳ Running…' : '🔄 Refresh Deals'}
            </button>
          </div>
        </div>

        {/* Tabs */}
        <nav className="tab-nav" role="tablist" aria-label="Scoring method">
          {TABS.map(tab => (
            <button
              key={tab.id}
              id={`tab-${tab.id}`}
              role="tab"
              aria-selected={activeTab === tab.id}
              className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </header>

      {/* Content */}
      <main className="app-main">
        {TABS.map(tab => (
          <div
            key={tab.id}
            role="tabpanel"
            aria-labelledby={`tab-${tab.id}`}
            hidden={activeTab !== tab.id}
          >
            {activeTab === tab.id && <ScoreTab mode={tab.mode} />}
          </div>
        ))}
      </main>

      <footer className="app-footer">
        <p>SerpAPI · Ollama <code>codegemma:7b</code> · Langfuse · FastAPI · Render</p>
      </footer>
    </div>
  )
}
