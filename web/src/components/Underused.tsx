import { useState } from 'react'
import { fmtAcres, fmtInt, fmtPct, fmtSqft } from '../format'
import { UNDERUSED_GROUP, UNDERUSED_GROUP_COLOR } from '../theme'
import type { Meta, Neighborhood, UnderusedLot } from '../types'
import { GapsNote, Source } from './Common'

function flags(l: UnderusedLot) {
  const f: string[] = []
  if (l.flag_city_owned) f.push('City-owned')
  if (l.flag_landmark) f.push('Landmark')
  if (l.flag_histdist) f.push('Historic district')
  if (l.flag_edesig) f.push('Environmental (E) designation')
  return f.join(' · ')
}

export function Underused({ n, meta }: { n: Neighborhood; meta: Meta }) {
  const [showAll, setShowAll] = useState(false)
  const { summary, lots, excluded_active_new_building, excluded_combined_site } = n.underused
  const total = summary.reduce((a, s) => a + s.lots, 0)
  const acres = summary.reduce((a, s) => a + s.acres, 0)
  const shown = showAll ? lots : lots.slice(0, 10)

  return (
    <section id="underused" aria-labelledby="underused-h">
      <h2 id="underused-h">Underused lots</h2>
      <p className="lede">
        <strong>{fmtInt(total)} lots</strong> ({fmtAcres(acres)}) in {n.name} are vacant, parking, or low-rise
        commercial buildings on land where zoning allows housing.
      </p>

      <div className="table-scroll">
        <table>
          <caption className="visually-hidden">Underused lots by type, {n.name}</caption>
          <thead>
            <tr>
              <th scope="col">Type</th>
              <th scope="col" className="num">Lots</th>
              <th scope="col" className="num">Land</th>
              <th scope="col" className="num">Unbuilt floor area allowed</th>
            </tr>
          </thead>
          <tbody>
            {summary.map((s) => (
              <tr key={s.category}>
                <th scope="row">
                  <span className="swatch" style={{ background: UNDERUSED_GROUP_COLOR[UNDERUSED_GROUP[s.category]] }} aria-hidden />{' '}
                  {s.label}
                </th>
                <td className="num">{fmtInt(s.lots)}</td>
                <td className="num">{fmtAcres(s.acres)}</td>
                <td className="num">{fmtSqft(s.unused_area)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {lots.length > 0 && (
        <>
          <h3>Lots with the most unbuilt room</h3>
          <div className="table-scroll">
            <table className="projects">
              <thead>
                <tr>
                  <th scope="col">Address</th>
                  <th scope="col">Today</th>
                  <th scope="col">Zoning</th>
                  <th scope="col" className="num">Lot size</th>
                  <th scope="col" className="num">Built</th>
                  <th scope="col" className="num">Unbuilt allowed</th>
                  <th scope="col">Notes</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((l) => (
                  <tr key={l.bbl}>
                    <th scope="row">{l.address || `Lot ${l.bbl}`}</th>
                    <td>{summary.find((s) => s.category === l.category)?.label}</td>
                    <td>{l.zonedist1}</td>
                    <td className="num">{fmtSqft(l.lotarea)}</td>
                    <td className="num">{fmtPct(l.pct_built)}</td>
                    <td className="num">{fmtSqft(l.unused_area)}</td>
                    <td>{flags(l)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {lots.length > 10 && (
              <button className="link-button" onClick={() => setShowAll(!showAll)}>
                {showAll ? 'Show fewer' : `Show all ${fmtInt(lots.length)} lots`}
              </button>
            )}
          </div>
        </>
      )}

      <GapsNote>
        <li>
          Lot types come from city tax records, which lag reality. Some "vacant" lots are active construction sites, and
          some parking lots are used differently than recorded.
        </li>
        <li>
          {fmtInt(excluded_active_new_building)} lots that already have a new building in the pipeline are left out.
        </li>
        <li>
          {fmtInt(excluded_combined_site)} lots are left out because they're part of a combined zoning lot (or sold their
          development rights) and the combined site has already used most of its allowed floor area.
        </li>
        <li>
          Lots under 2,000 sq ft, alley lots, NYCHA land, and government sites like schools and firehouses are left out.
        </li>
        <li>Being underused doesn't mean a lot is for sale or that building there is practical.</li>
        <li><strong>Not legal advice.</strong> Zoning figures are estimates, not a zoning determination.</li>
      </GapsNote>
      <Source>
        Source: NYC Department of City Planning, PLUTO {meta.releases.pluto.version}; Housing Database{' '}
        {meta.releases.housingdb.version}. Low-rise warehouses, retail and auto uses count only if they're two floors
        or less (warehouses) and under 25% of allowed floor area.
      </Source>
    </section>
  )
}
