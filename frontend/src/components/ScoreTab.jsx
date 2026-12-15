import { useState, useEffect } from 'react'
import DealCard from './DealCard'
import Filters from './Filters'
import { fetchLLMDeals, fetchRuleDeals } from '../api'

const DEFAULT_FILTERS = { airport: '', month: '', region: '' }

function EmptyState({ loading, error }) {
  if (loading) return (
    <div className="empty-state">
      <div className="spinner" aria-label="Loading deals" />
      <p>Fetching deals…</p>
    </div>
  )
  if (error) return (
    <div className="empty-state error">
      <span>⚠️</span>
      <p>{error}</p>
    </div>
  )
  return (
    <div className="empty-state">
      <span className="empty-icon">✈️</span>
      <p>No deals found. Try different filters or trigger an ingest.</p>
    </div>
  )
}

export default function ScoreTab({ mode }) {
  const [deals, setDeals]     = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError]     = useState(null)
  const [filters, setFilters] = useState(DEFAULT_FILTERS)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)

    const fetch = mode === 'llm' ? fetchLLMDeals : fetchRuleDeals
    fetch(filters)
      .then(data => { if (active) { setDeals(data); setLoading(false) } })
      .catch(err  => { if (active) { setError(err.message); setLoading(false) } })

    return () => { active = false }
  }, [mode, filters])

  return (
    <section className="score-tab" aria-label={mode === 'llm' ? 'LLM scored deals' : 'Rule scored deals'}>
      <div className="tab-header">
        <div className="tab-info">
          {mode === 'llm' ? (
            <>
              <h2>🤖 AI Scored Deals</h2>
              <p>Powered by <code>codegemma:7b</code> via Ollama — rated 1–10</p>
            </>
          ) : (
            <>
              <h2>📐 Rule-Based Deals</h2>
              <p>Price ≤ 60% of median · Layover ≤ 8h · Trusted airline</p>
            </>
          )}
        </div>
        <div className="deal-count">
          {!loading && !error && <span>{deals.length} deal{deals.length !== 1 ? 's' : ''}</span>}
        </div>
      </div>

      <Filters filters={filters} onChange={setFilters} />

      <div className="deals-list" role="list">
        {deals.length > 0
          ? deals.map(d => <DealCard key={d.id} deal={d} mode={mode} />)
          : <EmptyState loading={loading} error={error} />
        }
      </div>
    </section>
  )
}
