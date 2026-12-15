const BASE = '/api'

export async function fetchLLMDeals(filters = {}) {
  const params = new URLSearchParams()
  if (filters.airport)   params.set('airport', filters.airport)
  if (filters.month)     params.set('month',   filters.month)
  if (filters.region)    params.set('region',  filters.region)
  if (filters.min_score) params.set('min_score', filters.min_score)
  const url = `${BASE}/deals${params.size ? '?' + params : ''}`
  const res = await fetch(url)
  if (!res.ok) throw new Error(`Deals fetch failed: ${res.status}`)
  return res.json()
}

export async function fetchRuleDeals(filters = {}) {
  const params = new URLSearchParams()
  if (filters.airport) params.set('airport', filters.airport)
  if (filters.month)   params.set('month',   filters.month)
  if (filters.region)  params.set('region',  filters.region)
  const url = `${BASE}/deals/rules${params.size ? '?' + params : ''}`
  const res = await fetch(url)
  if (!res.ok) throw new Error(`Rule deals fetch failed: ${res.status}`)
  return res.json()
}

/**
 * Trigger ingest pipeline.
 * @param {string[]} countries - Array of country names from the picker.
 *                               Empty array / undefined = search all.
 */
export async function triggerIngest(countries = []) {
  const params = new URLSearchParams()
  if (countries && countries.length > 0) {
    params.set('countries', countries.join(','))
  }
  const url = `${BASE}/ingest${params.size ? '?' + params : ''}`
  const res = await fetch(url, { method: 'POST' })
  if (!res.ok) throw new Error(`Ingest failed: ${res.status}`)
  return res.json()
}
