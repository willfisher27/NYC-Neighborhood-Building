import { useEffect, useMemo, useState } from 'react'
import type { MouseEvent } from 'react'
import { Acknowledgements } from './components/Acknowledgements'
import { AddressSearch } from './components/AddressSearch'
import { AddressView } from './components/AddressView'
import { Built } from './components/Built'
import { ZoningChanges } from './components/ZoningChanges'
import { Capacity } from './components/Capacity'
import { Compare } from './components/Compare'
import { MapErrorBoundary, NeighborhoodMap } from './components/NeighborhoodMap'
import { Pipeline } from './components/Pipeline'
import { Underused } from './components/Underused'
import { dataUrl } from './data'
import type { Meta, Neighborhood, NtaIndexRow } from './types'

const DEFAULT_NTA = 'BK0101' // Greenpoint: the Phase 1 vertical slice
const COMPARE = 'COMPARE'
const LOT = /^LOT\/([1-5]\d{9})$/ // #lot/<BBL>: address lookup (methodology.md §5)

const codeFromHash = () => window.location.hash.replace('#', '').toUpperCase() || DEFAULT_NTA

async function getJson<T>(path: string): Promise<T> {
  const r = await fetch(path)
  if (!r.ok) throw new Error(`${path}: ${r.status}`)
  return r.json() as Promise<T>
}

// Section links scroll without replacing the #NTA hash used for the neighborhood.
function jump(e: MouseEvent, id: string) {
  e.preventDefault()
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' })
}

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [index, setIndex] = useState<NtaIndexRow[]>([])
  const [code, setCode] = useState(codeFromHash)
  const [nta, setNta] = useState<Neighborhood | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([getJson<Meta>(dataUrl('meta.json')), getJson<NtaIndexRow[]>(dataUrl('ntas.json'))])
      .then(([m, i]) => {
        setMeta(m)
        setIndex(i)
      })
      .catch((e) => setError(String(e)))
    const onHash = () => setCode(codeFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  useEffect(() => {
    window.scrollTo(0, 0)
    if (code === COMPARE || code.startsWith('LOT/')) return
    let live = true
    getJson<Neighborhood>(dataUrl(`nta/${code}.json`))
      .then((d) => live && setNta(d))
      .catch(() => live && setError(`We couldn't find neighborhood ${code}.`))
    return () => {
      live = false
    }
  }, [code])

  const byBorough = useMemo(() => {
    const g: Record<string, NtaIndexRow[]> = {}
    for (const r of index.filter((r) => !r.non_residential)) (g[r.borough] ??= []).push(r)
    return g
  }, [index])

  if (error)
    return (
      <main className="page">
        <p role="alert">Something went wrong loading the data. {error}</p>
      </main>
    )
  const isCompare = code === COMPARE
  const lotBbl = LOT.exec(code)?.[1] ?? null
  const isLot = code.startsWith('LOT/')
  if (isLot && !lotBbl)
    return (
      <main className="page">
        <p role="alert">
          That link doesn't point to a tax lot. <a href={`#${DEFAULT_NTA}`}>Go to the neighborhood view</a>.
        </p>
      </main>
    )
  if (!meta || (!isCompare && !lotBbl && !nta))
    return (
      <main className="page">
        <p aria-live="polite">Loading…</p>
      </main>
    )

  return (
    <>
      <header className="site-header">
        <div className="page">
          <p className="eyebrow">NYC Housing Near You</p>
          <h1>
            {lotBbl ? 'Near an address' : isCompare || !nta ? 'Compare neighborhoods' : nta.name}
            {!isCompare && !lotBbl && nta && <span className="borough">{nta.borough}</span>}
            {!isCompare && !lotBbl && nta?.zoning_changes.fast_track && (
              <a className="badge badge-link" href="#zoning" onClick={(e) => jump(e, 'zoning')}>
                Affordable Housing Fast Track
              </a>
            )}
          </h1>
          <label className="picker">
            <span>Neighborhood</span>
            <select value={isCompare || lotBbl ? '' : code} onChange={(e) => (window.location.hash = e.target.value)}>
              {(isCompare || lotBbl) && <option value="">Choose a neighborhood…</option>}
              {Object.entries(byBorough).map(([boro, rows]) => (
                <optgroup key={boro} label={boro}>
                  {rows.map((r) => (
                    <option key={r.code} value={r.code}>
                      {r.name}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </label>
          <a className="compare-link" href={isCompare ? `#${DEFAULT_NTA}` : '#compare'}>
            {isCompare ? '← Back to a neighborhood' : 'Compare all neighborhoods →'}
          </a>
          <AddressSearch />
          {!isCompare && !lotBbl && (
          <nav className="jump" aria-label="Sections">
            <a href="#built" onClick={(e) => jump(e, 'built')}>Built</a>
            <a href="#pipeline" onClick={(e) => jump(e, 'pipeline')}>Coming soon</a>
            <a href="#capacity" onClick={(e) => jump(e, 'capacity')}>Room to grow</a>
            <a href="#zoning" onClick={(e) => jump(e, 'zoning')}>Zoning changes</a>
            <a href="#underused" onClick={(e) => jump(e, 'underused')}>Underused lots</a>
            <a href="#about" onClick={(e) => jump(e, 'about')}>About the data</a>
          </nav>
          )}
        </div>
      </header>
      <main className="page">
        {lotBbl ? (
          <AddressView key={lotBbl} bbl={lotBbl} meta={meta} index={index} />
        ) : isCompare || !nta ? (
          <Compare index={index} meta={meta} />
        ) : (
          <>
            <MapErrorBoundary key={nta.code}>
              <NeighborhoodMap n={nta} tiles={meta.tiles} />
            </MapErrorBoundary>
            <Built n={nta} meta={meta} />
            <Pipeline n={nta} meta={meta} />
            <Capacity n={nta} meta={meta} citywidePct={meta.citywide.pct_built_std} />
            <ZoningChanges n={nta} meta={meta} />
            <Underused n={nta} meta={meta} />
          </>
        )}
      </main>
      <div className="page">
        <Acknowledgements meta={meta} />
      </div>
    </>
  )
}
