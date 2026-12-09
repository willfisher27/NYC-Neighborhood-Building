import { useMemo, useState } from 'react'
import { fmtAcres, fmtInt, fmtPct, fmtSigned } from '../format'
import type { Meta, NtaIndexRow } from '../types'
import { GapsNote, Source } from './Common'

type Key = 'name' | 'built_per_1000' | 'built_net' | 'pipeline_late_per_1000' | 'pipeline_late' | 'pct_built_std' | 'underused_acres'

const COLUMNS: { key: Key; label: string; help: string; num: boolean; fmt: (r: NtaIndexRow) => string }[] = [
  { key: 'name', label: 'Neighborhood', help: '', num: false, fmt: (r) => r.name },
  {
    key: 'built_per_1000',
    label: 'Built per 1,000 homes',
    help: 'Net homes finished since 2010, per 1,000 homes counted in the 2020 Census.',
    num: true,
    fmt: (r) => fmtSigned(Math.round(r.built_per_1000 ?? 0)),
  },
  { key: 'built_net', label: 'Built since 2010', help: 'Net homes finished since 2010.', num: true, fmt: (r) => fmtSigned(r.built_net) },
  {
    key: 'pipeline_late_per_1000',
    label: 'Permitted per 1,000 homes',
    help: 'Net homes permitted or partly finished, per 1,000 homes in 2020.',
    num: true,
    fmt: (r) => fmtSigned(Math.round(r.pipeline_late_per_1000 ?? 0)),
  },
  { key: 'pipeline_late', label: 'Permitted', help: 'Net homes permitted or partly finished.', num: true, fmt: (r) => fmtSigned(r.pipeline_late) },
  {
    key: 'pct_built_std',
    label: '% of allowed floor area built',
    help: 'Floor area built, as a share of what zoning allows on lots where housing is allowed.',
    num: true,
    fmt: (r) => fmtPct(r.pct_built_std),
  },
  { key: 'underused_acres', label: 'Underused land', help: 'Vacant, parking and low-rise commercial lots where housing is allowed.', num: true, fmt: (r) => fmtAcres(r.underused_acres) },
]

export function Compare({ index, meta }: { index: NtaIndexRow[]; meta: Meta }) {
  const [sort, setSort] = useState<{ key: Key; desc: boolean }>({ key: 'built_per_1000', desc: true })
  const [borough, setBorough] = useState('All')
  const boroughs = useMemo(() => ['All', ...Array.from(new Set(index.map((r) => r.borough))).sort()], [index])

  const rows = useMemo(() => {
    const r = index.filter((x) => !x.non_residential && (borough === 'All' || x.borough === borough))
    const val = (x: NtaIndexRow) => x[sort.key] ?? (sort.desc ? -Infinity : Infinity)
    return r.sort((a, b) => {
      const va = val(a)
      const vb = val(b)
      const c = typeof va === 'string' ? va.localeCompare(vb as string) : (va as number) - (vb as number)
      return sort.desc ? -c : c
    })
  }, [index, sort, borough])

  const nonRes = index.filter((x) => x.non_residential).length

  return (
    <section aria-labelledby="compare-h">
      <h2 id="compare-h" className="visually-hidden">Compare neighborhoods</h2>
      <p className="explain">
        Compare how much housing each neighborhood has added, what's permitted, and how much room zoning leaves. Counts
        are divided by the number of homes in 2020 so big and small neighborhoods can be compared. Click a column to sort,
        or a name to open that neighborhood. "Fast Track" marks the 12 community districts where rezonings that add
        affordable housing get a shorter review from 2027.
      </p>
      <fieldset className="segmented" style={{ flexWrap: 'wrap' }}>
        <legend className="visually-hidden">Borough</legend>
        {boroughs.map((b) => (
          <label key={b}>
            <input type="radio" name="borough" checked={borough === b} onChange={() => setBorough(b)} /> {b}
          </label>
        ))}
      </fieldset>
      <div className="table-scroll">
        <table className="compare">
          <caption className="visually-hidden">
            {rows.length} neighborhoods, sorted by {COLUMNS.find((c) => c.key === sort.key)?.label}
          </caption>
          <thead>
            <tr>
              <th scope="col" className="num">#</th>
              {COLUMNS.map((c) => (
                <th
                  key={c.key}
                  scope="col"
                  className={c.num ? 'num' : undefined}
                  aria-sort={sort.key === c.key ? (sort.desc ? 'descending' : 'ascending') : 'none'}
                  title={c.help}
                >
                  <button
                    className="sort-button"
                    onClick={() => setSort((s) => ({ key: c.key, desc: s.key === c.key ? !s.desc : c.key !== 'name' }))}
                  >
                    {c.label}
                    <span aria-hidden> {sort.key === c.key ? (sort.desc ? '▼' : '▲') : ''}</span>
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={r.code}>
                <td className="num rank">{i + 1}</td>
                <th scope="row">
                  <a href={`#${r.code}`}>{r.name}</a>
                  <span className="sub">
                    {r.borough}
                    {r.fast_track && ' · Fast Track'}
                  </span>
                </th>
                {COLUMNS.slice(1).map((c) => (
                  <td key={c.key} className="num">
                    {c.fmt(r)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <dl className="stage-help">
        {COLUMNS.slice(1).map((c) => (
          <div key={c.key}>
            <dt>{c.label}</dt>
            <dd>{c.help}</dd>
          </div>
        ))}
      </dl>
      <GapsNote>
        <li>
          {fmtInt(nonRes)} areas that are mostly parks, cemeteries, airports or other non-residential land are left out.
        </li>
        <li>
          Neighborhoods are City Planning's 2020 Neighborhood Tabulation Areas, which may not match how residents draw the
          lines.
        </li>
        <li>
          The 2020 home count already includes homes built 2010–2020, so fast-growing places look slightly less
          extreme than against a 2010 count.
        </li>
        <li>% of allowed floor area built measures floor area, not homes.</li>
      </GapsNote>
      <Source>
        Sources: City Planning Housing Database {meta.releases.housingdb.version} and its neighborhood summary (2020 Census
        homes); PLUTO {meta.releases.pluto.version}.
      </Source>
    </section>
  )
}
