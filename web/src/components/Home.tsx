import type { NtaIndexRow } from '../types'
import { AddressSearch } from './AddressSearch'
import { NeighborhoodPicker } from './NeighborhoodPicker'

// Landing page: one card per mode, each with what it shows and how to start.
export function Home({ index, lastNta }: { index: NtaIndexRow[]; lastNta: string | null }) {
  const n = index.filter((r) => !r.non_residential).length
  const last = index.find((r) => r.code === lastNta)
  return (
    <main className="page home">
      <div className="hero">
        <h1>NYC Housing Near You</h1>
        <p className="hero-lede">
          How housing is changing across New York City: homes built since 2010, what's on the way, and how much more
          zoning allows.
        </p>
      </div>
      <div className="mode-cards">
        <section className="mode-card" aria-labelledby="mode-nta">
          <h2 id="mode-nta">Explore a neighborhood</h2>
          <p>
            Pick one of {n} neighborhoods to see homes finished since 2010, what's permitted or under construction, how
            much of what zoning allows has been built, recent rezonings, and vacant or underused lots, all on a map.
          </p>
          <NeighborhoodPicker index={index} value="" />
          {last && (
            <p className="mode-alt">
              or go back to <a href={`#${last.code}`}>{last.name}</a>
            </p>
          )}
        </section>
        <section className="mode-card" aria-labelledby="mode-near">
          <h2 id="mode-near">Look up an address</h2>
          <p>
            Type an NYC address to see what zoning allows on that lot and how much of it is built, plus homes finished,
            under construction or planned nearby, and rezonings close by.
          </p>
          <AddressSearch label="Address" />
        </section>
        <section className="mode-card" aria-labelledby="mode-compare">
          <h2 id="mode-compare">Compare neighborhoods</h2>
          <p>
            See every neighborhood side by side, ranked by homes built, homes permitted, share of allowed floor area
            built, and underused land.
          </p>
          <a className="mode-button" href="#compare">
            See the rankings →
          </a>
        </section>
      </div>
    </main>
  )
}
