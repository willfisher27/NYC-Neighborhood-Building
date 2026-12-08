import { useState } from 'react'
import { Bar, BarChart, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { fmtDate, fmtInt, fmtSigned } from '../format'
import { STAGE_COLOR, css } from '../theme'
import type { Meta, Neighborhood, RecentStageKey, StageKey } from '../types'
import { DataTable, GapsNote, Source } from './Common'

const STAGE_HELP: Record<StageKey, string> = {
  filed: 'Application submitted to the Buildings Department; review not started.',
  under_review: 'Plans being reviewed, or approved but no permit yet.',
  permitted: 'Allowed to start construction. Work may or may not have begun.',
  partly_finished: 'Some apartments in a large building are already occupied.',
}

export function Pipeline({ n, meta }: { n: Neighborhood; meta: Meta }) {
  const [showAll, setShowAll] = useState(false)
  const { stages, early_units, late_units, projects } = n.pipeline
  const shown = showAll ? projects : projects.slice(0, 12)
  const stageLabel = Object.fromEntries(stages.map((s) => [s.stage, s.label])) as Record<StageKey, string>

  return (
    <section id="pipeline" aria-labelledby="pipeline-h">
      <h2 id="pipeline-h">Coming soon</h2>
      <p className="lede">
        <strong>{fmtSigned(late_units)} homes</strong> are permitted or under construction in {n.name}, and another{' '}
        <strong>{fmtSigned(early_units)}</strong> are in earlier stages of review.
      </p>
      <p className="explain">
        Projects early in review are much less certain to be built than permitted ones, so we show them separately.
      </p>

      <div className="stat-row">
        <div className="stat">
          <span className="stat-label">Permitted or partly finished</span>
          <span className="stat-value">{fmtSigned(late_units)}</span>
          <span className="stat-sub">homes, net</span>
        </div>
        <div className="stat">
          <span className="stat-label">Filed or under review</span>
          <span className="stat-value">{fmtSigned(early_units)}</span>
          <span className="stat-sub">homes, net · less certain</span>
        </div>
      </div>

      <div className="chart" role="img" aria-label={`Bar chart of net homes in the pipeline by stage in ${n.name}. Table below.`}>
        <ResponsiveContainer width="100%" height={170}>
          <BarChart data={stages} layout="vertical" margin={{ top: 4, right: 56, left: 8, bottom: 4 }} barCategoryGap="25%">
            <XAxis type="number" hide />
            <YAxis
              type="category"
              dataKey="label"
              width={120}
              tick={{ fill: css('text-primary'), fontSize: 13 }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              cursor={{ fill: css('hover') }}
              content={({ active, payload }) =>
                active && payload?.length ? (
                  <div className="tooltip">
                    <strong>{payload[0].payload.label}</strong>
                    <div>
                      {fmtSigned(payload[0].payload.units)} homes · {fmtInt(payload[0].payload.jobs)} projects
                    </div>
                    <div className="tooltip-help">{STAGE_HELP[payload[0].payload.stage as StageKey]}</div>
                  </div>
                ) : null
              }
            />
            <Bar dataKey="units" radius={[0, 4, 4, 0]} isAnimationActive={false}>
              {stages.map((s) => (
                <Cell key={s.stage} fill={STAGE_COLOR[s.stage]} />
              ))}
              <LabelList dataKey="units" position="right" formatter={(v) => fmtInt(Number(v))} fill={css('text-primary')} fontSize={13} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <dl className="stage-help">
        {stages.map((s) => (
          <div key={s.stage}>
            <dt>{s.label}</dt>
            <dd>{STAGE_HELP[s.stage]}</dd>
          </div>
        ))}
      </dl>
      <DataTable
        caption={`Homes in the pipeline by stage, ${n.name}`}
        columns={['Stage', 'Net homes', 'Projects']}
        rows={stages.map((s) => [s.label, fmtSigned(s.units), fmtInt(s.jobs)])}
      />

      <h3>Largest projects</h3>
      {projects.length === 0 ? (
        <p>No projects in the pipeline that add or remove homes.</p>
      ) : (
        <div className="table-scroll">
          <table className="projects">
            <thead>
              <tr>
                <th scope="col">Address</th>
                <th scope="col">Type</th>
                <th scope="col">Stage</th>
                <th scope="col" className="num">Net homes</th>
                <th scope="col">Filed</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((p) => (
                <tr key={p.job}>
                  <th scope="row">{p.address || '—'}</th>
                  <td>{p.type}</td>
                  <td>
                    <span className="swatch" style={{ background: STAGE_COLOR[p.stage] }} aria-hidden /> {stageLabel[p.stage]}
                  </td>
                  <td className="num">{fmtSigned(p.units)}</td>
                  <td>{fmtDate(p.filed)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {projects.length > 12 && (
            <button className="link-button" onClick={() => setShowAll(!showAll)}>
              {showAll ? 'Show fewer' : `Show all ${fmtInt(projects.length)} projects`}
            </button>
          )}
        </div>
      )}

      <RecentFilings n={n} meta={meta} />

      <GapsNote>
        <li>
          Projects that don't need public review are invisible until they file with the Buildings Department.
        </li>
        <li>A permit doesn't mean construction has started, and some permitted projects stall for years.</li>
        <li>
          <strong>Recent filings are unverified.</strong> They're what applicants told the Buildings Department, newer
          than City Planning's last review, and they count all apartments, which can include some hotel-style or
          single-room units that City Planning would leave out.
        </li>
        <li>Unit counts are what the applicant reported; final buildings often differ.</li>
      </GapsNote>
      <Source>
        Sources: NYC Department of City Planning, Housing Database {meta.releases.housingdb.version} (net Class A units
        for jobs filed, under review, permitted or partly complete; withdrawn jobs excluded). Recent filings: NYC
        Department of Buildings, DOB NOW job filings after {fmtDate(meta.releases.dobnow.filed_after)}, downloaded{' '}
        {fmtDate(meta.sources.dobnow?.pulled_at)}.
      </Source>
    </section>
  )
}

const DOB_TYPE_LABEL: Record<string, string> = {
  'ALT-CO - New Building with Existing Elements to Remain': 'New building (keeps parts of old)',
  'Alteration CO': 'Alteration',
  'Full Demolition': 'Demolition',
}

function RecentFilings({ n, meta }: { n: Neighborhood; meta: Meta }) {
  const [showAll, setShowAll] = useState(false)
  const { stages, total, projects } = n.recent
  const jobs = stages.reduce((a, s) => a + s.jobs, 0)
  const shown = showAll ? projects : projects.slice(0, 8)
  const label = Object.fromEntries(stages.map((s) => [s.stage, s.label])) as Record<RecentStageKey, string>
  return (
    <div className="recent">
      <h3>
        Recent filings <span className="badge">Not yet verified by City Planning</span>
      </h3>
      {jobs === 0 ? (
        <p className="explain">No new filings that add or remove homes after {fmtDate(meta.releases.dobnow.filed_after)}.</p>
      ) : (
        <>
          <p className="explain">
            After {fmtDate(meta.releases.dobnow.filed_after)}, {fmtInt(jobs)} more {jobs === 1 ? 'project has' : 'projects have'}{' '}
            filed with the Buildings Department, for <strong>{fmtSigned(total)} homes</strong> on net. These aren't in the
            totals above. On the map they're hollow rings.
          </p>
          <div className="table-scroll">
            <table className="projects">
              <thead>
                <tr>
                  <th scope="col">Address</th>
                  <th scope="col">Type</th>
                  <th scope="col">Stage</th>
                  <th scope="col" className="num">Net homes</th>
                  <th scope="col">Filed</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((p) => (
                  <tr key={p.job}>
                    <th scope="row">{p.address || '—'}</th>
                    <td>{DOB_TYPE_LABEL[p.type] ?? p.type}</td>
                    <td>
                      <span className="swatch ring" style={{ borderColor: STAGE_COLOR[p.stage] }} aria-hidden /> {label[p.stage]}
                    </td>
                    <td className="num">{fmtSigned(p.units)}</td>
                    <td>{fmtDate(p.filed)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {projects.length > 8 && (
              <button className="link-button" onClick={() => setShowAll(!showAll)}>
                {showAll ? 'Show fewer' : `Show all ${fmtInt(projects.length)} recent filings`}
              </button>
            )}
          </div>
        </>
      )}
    </div>
  )
}
