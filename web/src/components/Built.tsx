import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { fmtCompact, fmtInt, fmtSigned, units } from '../format'
import { JOB_TYPE_COLOR, css } from '../theme'
import type { Meta, Neighborhood } from '../types'
import { DataTable, GapsNote, Legend, Source } from './Common'

const SERIES = [
  { key: 'new_building', label: 'New buildings' },
  { key: 'alteration', label: 'Alterations (conversions, enlargements)' },
  { key: 'demolition', label: 'Demolitions' },
] as const

const axis = { stroke: css('axis'), fontSize: 12, tick: { fill: css('text-secondary') } }

export function Built({ n, meta }: { n: Neighborhood; meta: Meta }) {
  const s = n.built.series
  const first = s[0]?.year
  const last = s[s.length - 1]?.year
  const best = [...s].sort((a, b) => b.net - a.net)[0]
  const partialYear = last && meta.releases.housingdb.covers_through.startsWith(String(last))

  return (
    <section id="built" aria-labelledby="built-h">
      <h2 id="built-h">Homes built</h2>
      <p className="lede">
        Since {first}, {n.name} has gained <strong>{fmtSigned(n.built.total)} homes</strong> on net
        {best && best.net > 0 ? (
          <>
            {' '}
            — the most in {best.year} ({units(best.net)}).
          </>
        ) : (
          '.'
        )}
      </p>
      <p className="explain">
        Each bar is the number of homes finished that year: new buildings and alterations add homes, demolitions
        take them away (shown below the line).
        {partialYear && ` ${last} only covers January–June.`}
      </p>

      <Legend items={SERIES.map((x) => ({ label: x.label, color: JOB_TYPE_COLOR[x.key] }))} />
      <div className="chart" role="img" aria-label={`Bar chart of net homes completed per year in ${n.name}, ${first}–${last}. Table below.`}>
        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={s} stackOffset="sign" margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap="20%">
            <CartesianGrid vertical={false} stroke={css('grid')} />
            <XAxis dataKey="year" {...axis} tickLine={false} />
            <YAxis {...axis} tickFormatter={(v: number) => fmtCompact(v)} width={48} axisLine={false} tickLine={false} />
            <ReferenceLine y={0} stroke={css('axis')} />
            <Tooltip
              cursor={{ fill: css('hover') }}
              content={({ active, payload, label }) =>
                active && payload?.length ? (
                  <div className="tooltip">
                    <strong>{label}</strong>
                    {SERIES.map((x) => {
                      const v = payload[0].payload[x.key] as number
                      return v ? (
                        <div key={x.key}>
                          <span className="swatch" style={{ background: JOB_TYPE_COLOR[x.key] }} /> {x.label}: {fmtSigned(v)}
                        </div>
                      ) : null
                    })}
                    <div className="tooltip-total">Net: {fmtSigned(payload[0].payload.net as number)} homes</div>
                  </div>
                ) : null
              }
            />
            {SERIES.map((x) => (
              <Bar key={x.key} dataKey={x.key} stackId="a" fill={JOB_TYPE_COLOR[x.key]} stroke={css('surface')} strokeWidth={1} isAnimationActive={false} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>

      <h3 className="chart-title">Running total since {first}</h3>
      <div className="chart" role="img" aria-label={`Line chart of cumulative net homes gained in ${n.name}. Table below.`}>
        <ResponsiveContainer width="100%" height={140}>
          <LineChart data={s} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke={css('grid')} />
            <XAxis dataKey="year" {...axis} tickLine={false} />
            <YAxis {...axis} tickFormatter={(v: number) => fmtCompact(v)} width={48} axisLine={false} tickLine={false} />
            <Tooltip formatter={(v) => [fmtSigned(Number(v)), 'Homes gained since ' + first]} />
            <Line dataKey="cumulative" stroke={css('series-1')} strokeWidth={2} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <DataTable
        caption={`Net homes completed per year, ${n.name}`}
        columns={['Year', 'New buildings', 'Alterations', 'Demolitions', 'Net', 'Running total']}
        rows={s.map((r) => [r.year, fmtInt(r.new_building), fmtInt(r.alteration), fmtInt(r.demolition), fmtSigned(r.net), fmtSigned(r.cumulative)])}
      />

      <GapsNote>
        <li>Only legal, permitted work. Illegal conversions and unpermitted units (like some basement apartments) aren't counted.</li>
        <li>A home counts when the building gets its first certificate of occupancy, which can be months after people move in.</li>
        <li>Demolitions are dated when the demolition permit is issued, not when the building comes down.</li>
        <li>Hotels, dorms, shelters and other non-apartment housing are left out.</li>
      </GapsNote>
      <Source>
        Source: NYC Department of City Planning, Housing Database {meta.releases.housingdb.version} (covers through{' '}
        {meta.releases.housingdb.covers_through}). Net Class A units by year of completion.
      </Source>
    </section>
  )
}
