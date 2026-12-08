import { useEffect, useMemo, useState } from 'react'
import type { MouseEvent } from 'react'
import { Acknowledgements } from './components/Acknowledgements'
import { Built } from './components/Built'
import { Capacity } from './components/Capacity'
import { NeighborhoodMap } from './components/NeighborhoodMap'
import { Pipeline } from './components/Pipeline'
import { Underused } from './components/Underused'
import type { Meta, Neighborhood, NtaIndexRow } from './types'

const DEFAULT_NTA = 'BK0101' // Greenpoint: the Phase 1 vertical slice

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
    Promise.all([getJson<Meta>('/data/meta.json'), getJson<NtaIndexRow[]>('/data/ntas.json')])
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
    let live = true
    getJson<Neighborhood>(`/data/nta/${code}.json`)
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
  if (!meta || !nta)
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
            {nta.name}
            <span className="borough">{nta.borough}</span>
          </h1>
          <label className="picker">
            <span>Neighborhood</span>
            <select value={code} onChange={(e) => (window.location.hash = e.target.value)}>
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
          <nav className="jump" aria-label="Sections">
            <a href="#built" onClick={(e) => jump(e, 'built')}>Built</a>
            <a href="#pipeline" onClick={(e) => jump(e, 'pipeline')}>Coming soon</a>
            <a href="#capacity" onClick={(e) => jump(e, 'capacity')}>Room to grow</a>
            <a href="#underused" onClick={(e) => jump(e, 'underused')}>Underused lots</a>
            <a href="#about" onClick={(e) => jump(e, 'about')}>About the data</a>
          </nav>
        </div>
      </header>
      <main className="page">
        <NeighborhoodMap n={nta} />
        <Built n={nta} meta={meta} />
        <Pipeline n={nta} meta={meta} />
        <Capacity n={nta} meta={meta} citywidePct={meta.citywide.pct_built_std} />
        <Underused n={nta} meta={meta} />
      </main>
      <div className="page">
        <Acknowledgements meta={meta} />
      </div>
    </>
  )
}
