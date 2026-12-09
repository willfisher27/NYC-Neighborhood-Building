// Address lookup proxy (D11, D21): browser -> /api/geocode?q=... -> NYC Geoclient v2 search.
// Keeps the subscription key server-side. Addresses are not logged or stored (O10 lean);
// responses are cached at Vercel's CDN by URL.

const GEOCLIENT = 'https://api.nyc.gov/geoclient/v2/search.json'

import type { GeocodeMatch, GeocodeResult } from '../src/geocode-types.ts'

type GeoResponse = Record<string, string | number | null | undefined>
type GeoResult = { level: string; status: string; request: string; response: GeoResponse }

const num = (v: unknown) => {
  const n = typeof v === 'number' ? v : Number(v)
  return v == null || v === '' || Number.isNaN(n) ? null : n
}
const str = (v: unknown) => (v == null || v === '' ? null : String(v).trim())
const title = (s: string) => s.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase())

export function toMatches(results: GeoResult[]): GeocodeMatch[] {
  const seen = new Set<string>()
  const out: GeocodeMatch[] = []
  for (const r of results) {
    const g = r.response ?? {}
    const condo = str(g.condominiumBillingBbl)
    const bbl = condo && !/^0+$/.test(condo) ? condo : str(g.bbl)
    // skip results without a real tax lot (bridges, malls: lot 9000+), and duplicates
    if (!bbl || !/^\d{10}$/.test(bbl) || Number(bbl.slice(6)) >= 9000 || seen.has(bbl)) continue
    const isBbl = r.request?.startsWith('bbl')
    if (!isBbl && !str(g.houseNumber)) continue
    seen.add(bbl)
    const boro = title(String(g.firstBoroughName ?? '')).replace('Staten Is', 'Staten Island')
    out.push({
      label: isBbl
        ? `Lot ${bbl}, ${boro}`
        : `${g.houseNumber} ${title(String(g.firstStreetNameNormalized ?? ''))}, ${boro}`,
      bbl,
      bin: str(g.buildingIdentificationNumber),
      lat: num(g.latitude),
      lon: num(g.longitude),
      x: num(g.xCoordinate),
      y: num(g.yCoordinate),
      nta: str(g.nta2020),
      exact: r.status === 'EXACT_MATCH',
    })
  }
  return out.slice(0, 6)
}

const json = (body: GeocodeResult, status = 200, cache = 'no-store') =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', 'Cache-Control': cache },
  })

export async function GET(request: Request): Promise<Response> {
  const q = (new URL(request.url).searchParams.get('q') ?? '').replace(/\s+/g, ' ').trim()
  if (q.length < 3 || q.length > 120) return json({ status: 'bad_request', matches: [] }, 400)
  const key = process.env.GEOCLIENT_SUBSCRIPTION_KEY
  if (!key) return json({ status: 'unavailable', matches: [] }, 503)

  let data: { status: string; results?: GeoResult[] }
  try {
    const r = await fetch(`${GEOCLIENT}?input=${encodeURIComponent(q)}`, {
      headers: { 'Ocp-Apim-Subscription-Key': key },
      signal: AbortSignal.timeout(8000),
    })
    if (!r.ok) return json({ status: 'unavailable', matches: [] }, 502)
    data = (await r.json()) as typeof data
  } catch {
    return json({ status: 'unavailable', matches: [] }, 502)
  }
  const matches = data.status === 'OK' ? toMatches(data.results ?? []) : []
  // A day at the CDN: addresses don't move, and this keeps us well under Geoclient's limits.
  return json(
    { status: matches.length ? 'ok' : 'not_found', matches },
    200,
    'public, max-age=0, s-maxage=86400, stale-while-revalidate=604800',
  )
}
