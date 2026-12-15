import { useState } from 'react'

const AIRPORTS = ['', 'HYD', 'BOM', 'DEL', 'MAA', 'BLR', 'CCU']
const REGIONS  = ['', 'international', 'domestic_ne']

function monthOptions() {
  const opts = [{ label: 'Any month', value: '' }]
  const now = new Date()
  for (let i = 0; i < 6; i++) {
    const d = new Date(now.getFullYear(), now.getMonth() + i, 1)
    const v = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
    const l = d.toLocaleString('en-IN', { month: 'long', year: 'numeric' })
    opts.push({ label: l, value: v })
  }
  return opts
}

export default function Filters({ filters, onChange }) {
  const months = monthOptions()

  const set = (key) => (e) => onChange({ ...filters, [key]: e.target.value })

  return (
    <div className="filters">
      <select id="filter-airport" value={filters.airport} onChange={set('airport')} aria-label="Filter by airport">
        <option value="">All airports</option>
        {AIRPORTS.filter(Boolean).map(a => (
          <option key={a} value={a}>{a}</option>
        ))}
      </select>

      <select id="filter-month" value={filters.month} onChange={set('month')} aria-label="Filter by month">
        {months.map(m => (
          <option key={m.value} value={m.value}>{m.label}</option>
        ))}
      </select>

      <select id="filter-region" value={filters.region} onChange={set('region')} aria-label="Filter by region">
        <option value="">All regions</option>
        <option value="international">🌍 International</option>
        <option value="domestic_ne">🇮🇳 Domestic NE</option>
      </select>
    </div>
  )
}
