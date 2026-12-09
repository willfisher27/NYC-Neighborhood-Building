// Shared by the /api/geocode function and the app.
export interface GeocodeMatch {
  label: string
  bbl: string // tax-lot BBL (condo billing BBL when the address is a condo unit lot)
  bin: string | null
  lat: number | null
  lon: number | null
  x: number | null // NY State Plane feet (EPSG:2263)
  y: number | null
  nta: string | null
  exact: boolean
}

export interface GeocodeResult {
  status: 'ok' | 'not_found' | 'bad_request' | 'unavailable'
  matches: GeocodeMatch[]
}
