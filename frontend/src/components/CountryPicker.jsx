/* CountryPicker.jsx — Modal shown before triggering ingest */
import { useEffect, useState } from 'react'
import './CountryPicker.css'

export default function CountryPicker({ onConfirm, onCancel }) {
  const [countries, setCountries] = useState([])
  const [selected, setSelected] = useState(new Set())
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetch('/api/countries')
      .then(r => r.json())
      .then(data => {
        setCountries(data)
        // Default: select all international countries
        const defaults = new Set(data.filter(c => c.region === 'international').map(c => c.name))
        setSelected(defaults)
        setLoading(false)
      })
      .catch(() => setLoading(false))
  }, [])

  const toggle = (name) => {
    setSelected(prev => {
      const next = new Set(prev)
      next.has(name) ? next.delete(name) : next.add(name)
      return next
    })
  }

  const selectAll = () => setSelected(new Set(countries.map(c => c.name)))
  const clearAll  = () => setSelected(new Set())

  const intl = countries.filter(c => c.region === 'international')
  const domestic = countries.filter(c => c.region === 'domestic_ne')

  return (
    <div className="cp-overlay" onClick={onCancel}>
      <div className="cp-modal" onClick={e => e.stopPropagation()}>
        <div className="cp-header">
          <div>
            <h2 className="cp-title">✈️ Where to search?</h2>
            <p className="cp-sub">Select countries to find deals from Indian airports</p>
          </div>
          <button className="cp-close" onClick={onCancel}>✕</button>
        </div>

        {loading ? (
          <div className="cp-loading">Loading destinations…</div>
        ) : (
          <>
            <div className="cp-actions">
              <button className="cp-btn-text" onClick={selectAll}>Select all</button>
              <span className="cp-divider">·</span>
              <button className="cp-btn-text" onClick={clearAll}>Clear</button>
              <span className="cp-selected-count">{selected.size} selected</span>
            </div>

            <div className="cp-section-label">🌍 International</div>
            <div className="cp-grid">
              {intl.map(c => (
                <button
                  key={c.name}
                  className={`cp-chip ${selected.has(c.name) ? 'cp-chip--on' : ''}`}
                  onClick={() => toggle(c.name)}
                >
                  <span className="cp-emoji">{c.emoji}</span>
                  <span className="cp-cname">{c.name}</span>
                  <span className="cp-airports">{c.airports.join(', ')}</span>
                </button>
              ))}
            </div>

            {domestic.length > 0 && (
              <>
                <div className="cp-section-label">🇮🇳 Domestic (NE India)</div>
                <div className="cp-grid">
                  {domestic.map(c => (
                    <button
                      key={c.name}
                      className={`cp-chip ${selected.has(c.name) ? 'cp-chip--on' : ''}`}
                      onClick={() => toggle(c.name)}
                    >
                      <span className="cp-emoji">{c.emoji}</span>
                      <span className="cp-cname">{c.name}</span>
                      <span className="cp-airports">{c.airports.join(', ')}</span>
                    </button>
                  ))}
                </div>
              </>
            )}
          </>
        )}

        <div className="cp-footer">
          <button className="cp-btn-cancel" onClick={onCancel}>Cancel</button>
          <button
            className="cp-btn-confirm"
            disabled={selected.size === 0}
            onClick={() => onConfirm([...selected])}
          >
            🔍 Find Deals ({selected.size} {selected.size === 1 ? 'country' : 'countries'})
          </button>
        </div>
      </div>
    </div>
  )
}
