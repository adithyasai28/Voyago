const VERDICT_CONFIG = {
  great:   { color: 'var(--green)',  icon: '🔥', label: 'Great Deal' },
  good:    { color: 'var(--blue)',   icon: '✈️', label: 'Good Deal'  },
  average: { color: 'var(--yellow)', icon: '😐', label: 'Average'    },
  skip:    { color: 'var(--red)',    icon: '❌', label: 'Skip'       },
}

const FLAG_LABELS = {
  price_below_median: '💸 Below Median',
  short_layover:      '⏱ Short Layover',
  trusted_airline:    '✅ Trusted Airline',
}

function ScoreBadge({ score }) {
  const color = score >= 8 ? 'var(--green)' : score >= 5 ? 'var(--blue)' : 'var(--red)'
  return (
    <div className="score-badge" style={{ '--badge-color': color }}>
      <span className="score-number">{score}</span>
      <span className="score-label">/10</span>
    </div>
  )
}

function RuleBadge({ score }) {
  return (
    <div className="rule-badge" style={{ '--badge-color': score ? 'var(--green)' : 'var(--muted)' }}>
      {score ? '✓' : '✗'}
    </div>
  )
}

export default function DealCard({ deal, mode }) {
  const isLLM = mode === 'llm'
  const verdict = VERDICT_CONFIG[deal.verdict] || VERDICT_CONFIG.average

  const handleCardClick = () => {
    if (deal.book_url) {
      window.open(deal.book_url, '_blank', 'noopener')
    }
  }

  return (
    <article 
      className="deal-card" 
      aria-label={`${deal.origin} to ${deal.destination}`}
      onClick={handleCardClick}
      style={{ cursor: deal.book_url ? 'pointer' : 'default' }}
    >
      {/* Left: Score */}
      <div className="card-score">
        {isLLM ? <ScoreBadge score={deal.score} /> : <RuleBadge score={deal.score} />}
      </div>

      {/* Center: Route + details */}
      <div className="card-body">
        <div className="card-route">
          <span className="airport-code">{deal.origin}</span>
          <span className="route-arrow">✈</span>
          <span className="airport-code">{deal.destination}</span>
          <span className="region-pill">{deal.region === 'domestic_ne' ? '🇮🇳 NE India' : '🌍 Intl'}</span>
        </div>

        <div className="card-meta">
          <span>🏢 {deal.airline || 'Unknown'}</span>
          {deal.layover_mins > 0 && <span>⏱ {Math.floor(deal.layover_mins / 60)}h {deal.layover_mins % 60}m layover</span>}
          {deal.outbound_date && <span>📅 {deal.outbound_date}</span>}
        </div>

        {isLLM && deal.summary && (
          <p className="card-summary">{deal.summary}</p>
        )}

        {!isLLM && deal.flags?.length > 0 && (
          <div className="card-flags">
            {deal.flags.map(f => (
              <span key={f} className="flag-pill">{FLAG_LABELS[f] || f}</span>
            ))}
          </div>
        )}
      </div>

      {/* Right: Price + verdict + book button */}
      <div className="card-right">
        <div className="card-price">₹{deal.price?.toLocaleString('en-IN')}</div>
        {isLLM && (
          <div className="verdict-chip" style={{ '--chip-color': verdict.color }}>
            {verdict.icon} {verdict.label}
          </div>
        )}
        {deal.book_url && (
          <a
            className="book-btn"
            href={deal.book_url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={e => e.stopPropagation()}
            aria-label="Book this flight on Google Flights"
          >
            ✨ Book on Google Flights
          </a>
        )}
      </div>
    </article>
  )
}
