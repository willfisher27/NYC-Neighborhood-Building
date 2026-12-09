// Address lookup data (methodology.md §5, D14, D21): lot details from R2, nearby points from
// 1-mile grid files on the site, distances in NY State Plane feet (EPSG:2263).
import { dataUrl } from './data'
import type { GeocodeMatch, GeocodeResult } from './geocode-types'
import type { LotDetail, Meta, NearbyCell } from './types'

export type { GeocodeMatch }

export const FEET_PER_MILE = 5280
export const RADII_MI = [0.25, 0.5, 1] as const
export const DEFAULT_RADIUS_MI = 0.5

export async function geocode(q: string): Promise<GeocodeResult> {
  const r = await fetch(`/api/geocode?q=${encodeURIComponent(q)}`)
  if (r.status === 400) return { status: 'bad_request', matches: [] }
  if (!r.ok) return { status: 'unavailable', matches: [] }
  return (await r.json()) as GeocodeResult
}

// Keep what the geocoder said about a lot, for the label and as a location fallback.
export const rememberMatch = (m: GeocodeMatch) => sessionStorage.setItem(`geo:${m.bbl}`, JSON.stringify(m))
export const recallMatch = (bbl: string): GeocodeMatch | null => {
  try {
    return JSON.parse(sessionStorage.getItem(`geo:${bbl}`) ?? 'null') as GeocodeMatch | null
  } catch {
    return null
  }
}

export const isBbl = (s: string) => /^[1-5]\d{9}$/.test(s)

export async function loadLot(meta: Meta, bbl: string): Promise<LotDetail | null> {
  if (!meta.tiles) return null
  const key = `${bbl[0]}${Math.floor(Number(bbl.slice(1, 6)) / meta.tiles.lot_bucket)}`
  const r = await fetch(`${meta.tiles.lots_url}${key}.json`)
  if (!r.ok) return null
  const { c, r: recs } = (await r.json()) as { c: string[]; r: Record<string, unknown[]> }
  const row = recs[bbl]
  if (!row) return null
  return Object.fromEntries([['bbl', bbl], ...c.map((col, i) => [col, row[i]])]) as LotDetail
}

/** Projects and underused lots within `radiusFt` of (x, y), nearest first. */
export async function loadNearby(meta: Meta, x: number, y: number, radiusFt: number): Promise<NearbyCell> {
  const cell = meta.nearby.cell_ft
  const keys: string[] = []
  for (let cx = Math.floor((x - radiusFt) / cell); cx <= Math.floor((x + radiusFt) / cell); cx++)
    for (let cy = Math.floor((y - radiusFt) / cell); cy <= Math.floor((y + radiusFt) / cell); cy++)
      keys.push(`${cx}_${cy}`)
  const cells = await Promise.all(
    keys.map(async (k) => {
      const r = await fetch(dataUrl(`near/${k}.json`))
      // cells with no points don't exist (the static host may answer with the app page)
      if (!r.ok || !r.headers.get('content-type')?.includes('json')) return null
      return (await r.json()) as NearbyCell
    }),
  )
  const kinds = ['pipeline', 'recent', 'underused', 'rezoning', 'affordable', 'zoning_lot'] as const
  const out: NearbyCell = { pipeline: [], recent: [], underused: [], rezoning: [], affordable: [], zoning_lot: [] }
  for (const c of cells) {
    if (!c) continue
    for (const kind of kinds) {
      for (const p of c[kind] ?? []) {
        const dist = Math.hypot(p.x - x, p.y - y)
        if (dist <= radiusFt) (out[kind] as (typeof p)[]).push({ ...p, dist })
      }
    }
  }
  for (const kind of kinds) (out[kind] as { dist?: number }[]).sort((a, b) => a.dist! - b.dist!)
  return out
}

export const fmtMiles = (ft: number | undefined) =>
  ft == null ? '—' : ft < 528 ? `${Math.round(ft / 10) * 10} ft` : `${(ft / FEET_PER_MILE).toFixed(1)} mi`

/** Circle polygon for the map (display only; the filtering above is done in feet). */
export function circle(lat: number, lon: number, radiusFt: number, steps = 64): GeoJSON.Polygon {
  const rLat = radiusFt / 364000 // ~feet per degree latitude
  const rLon = rLat / Math.cos((lat * Math.PI) / 180)
  const ring: [number, number][] = []
  for (let i = 0; i <= steps; i++) {
    const t = (i / steps) * 2 * Math.PI
    ring.push([lon + rLon * Math.cos(t), lat + rLat * Math.sin(t)])
  }
  return { type: 'Polygon', coordinates: [ring] }
}

// PLUTO LandUse codes (pluto-fields.md)
export const LAND_USE: Record<string, string> = {
  '01': 'One- and two-family homes',
  '02': 'Multi-family walk-up',
  '03': 'Multi-family elevator building',
  '04': 'Mixed residential and commercial',
  '05': 'Commercial and office',
  '06': 'Industrial and manufacturing',
  '07': 'Transportation and utility',
  '08': 'Public facilities and institutions',
  '09': 'Open space and outdoor recreation',
  '10': 'Parking',
  '11': 'Vacant land',
}
