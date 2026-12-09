import { useEffect, useState } from 'react'
import type { MouseEvent } from 'react'
import { Acknowledgements } from './components/Acknowledgements'
import { AddressSearch } from './components/AddressSearch'
import { AddressView } from './components/AddressView'
import { Built } from './components/Built'
import { ZoningChanges } from './components/ZoningChanges'
import { Capacity } from './components/Capacity'
import { CityBackdrop } from './components/CityBackdrop'
import { Home } from './components/Home'
import { NeighborhoodPicker } from './components/NeighborhoodPicker'
import { Compare } from './components/Compare'
import { MapErrorBoundary, NeighborhoodMap } from './components/NeighborhoodMap'
import { Pipeline } from './components/Pipeline'
import { Underused } from './components/Underused'
import { dataUrl } from './data'
import type { Meta, Neighborhood, NtaIndexRow } from './types'

const HOME = '' // no hash: the landing page with the three modes
const COMPARE = 'COMPARE'
const LAST_NTA = 'lastNta' // localStorage: offered on the home page as "go back to …"
const lastNta = () => {
  try {
    return localStorage.getItem(LAST_NTA)
  } catch {
    return null
  }
}
const LOT = /^LOT\/([1-5]\d{9})$/ // #lot/<BBL>: address lookup (methodology.md §5)

const codeFromHash = () => window.location.hash.replace('#', '').toUpperCase()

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
    if (code === HOME || code === COMPARE || code.startsWith('LOT/')) return
    let live = true
    getJson<Neighborhood>(dataUrl(`nta/${code}.json`))
      .then((d) => {
        if (!live) return
        setNta(d)
        try {
          localStorage.setItem(LAST_NTA, d.code)
        } catch {
          /* private mode: no "go back to" link */
        }
      })
      .catch(() => live && setError(`We couldn't find neighborhood ${code}.`))
    return () => {
      live = false
    }
  }, [code])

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
          That link doesn't point to a tax lot. <a href="#">Go to the home page</a>.
        </p>
      </main>
    )
  const isHome = code === HOME
  const isNta = !isHome && !isCompare && !isLot
  if (!meta || (isNta && nta?.code !== code))
    return (
      <main className="page">
        <CityBackdrop />
        <p aria-live="polite">Loading…</p>
      </main>
    )

  if (isHome)
    return (
      <>
        <CityBackdrop />
        <Home index={index} lastNta={lastNta()} />
        <div className="page">
          <Acknowledgements meta={meta} />
        </div>
      </>
    )

  const mode = lotBbl ? 'Look up an address' : isCompare ? 'Compare neighborhoods' : 'Explore a neighborhood'
  return (
    <>
      <CityBackdrop />
      <header className="site-header">
        <div className="page">
          <nav className="crumbs" aria-label="Breadcrumb">
            <a href="#">← NYC Housing Near You</a>
            <span aria-current="page">{mode}</span>
          </nav>
          <h1>
            {lotBbl ? 'Near an address' : isCompare || !nta ? 'Compare neighborhoods' : nta.name}
            {isNta && nta && <span className="borough">{nta.borough}</span>}
            {isNta && nta?.zoning_changes.fast_track && (
              <a className="badge badge-link" href="#zoning" onClick={(e) => jump(e, 'zoning')}>
                Affordable Housing Fast Track
              </a>
            )}
          </h1>
          {isNta && <NeighborhoodPicker index={index} value={code} />}
          {lotBbl && <AddressSearch label="Look up another address" />}
          {isNta && (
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
