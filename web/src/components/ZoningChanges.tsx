import { fmtDate, fmtInt } from '../format'
import type { Meta, Neighborhood, Rezoning, RezoningStage } from '../types'
import { GapsNote, Source } from './Common'

export const REZONING_STAGE: Record<RezoningStage, string> = {
  in_review: 'In public review',
  filed: 'Filed, not yet in review',
  approved: 'Approved',
}

export const zapUrl = (meta: Meta, id: string) => meta.rezonings.project_url.replace('{}', encodeURIComponent(id))

/** §6: one line on the Affordable Housing Fast Track. */
export function FastTrackNote({ meta }: { meta: Meta }) {
  const ft = meta.fast_track
  return (
    <>
      This area is one of the 12 community districts on the city's <strong>Affordable Housing Fast Track</strong>, named
      because they built the least affordable housing in the past five years. From {fmtDate(ft.effective)} to{' '}
      {ft.through.slice(0, 4)}, rezonings here that add affordable housing get a shorter public review (about 90
      days instead of about 7 months) and the City Council no longer has the final say. It isn't a rezoning by itself:
      allowed floor area changes only if a rezoning is approved.
    </>
  )
}

function RezoningItem({ r, meta }: { r: Rezoning; meta: Meta }) {
  const status =
    r.stage === 'approved'
      ? `Approved ${fmtDate(r.approved)}`
      : r.stage === 'in_review'
        ? `In public review since ${fmtDate(r.certified)}`
        : `Filed ${fmtDate(r.filed)}, not yet in review`
  return (
    <li>
      <a href={zapUrl(meta, r.id)} target="_blank" rel="noreferrer">
        {r.name}
      </a>{' '}
      <span className="muted">
        · {status} · {fmtInt(r.lots)} {r.lots === 1 ? 'lot' : 'lots'} here
        {r.city_plan && ' · City neighborhood plan'}
        {r.mih && ' · Mandatory Inclusionary Housing'}
      </span>
      {r.stage === 'approved' && r.after_pluto && (
        <span className="badge">Not yet in our numbers</span>
      )}
    </li>
  )
}

export function ZoningChanges({ n, meta }: { n: Neighborhood; meta: Meta }) {
  const z = n.zoning_changes
  const pending = z.rezonings.filter((r) => r.stage !== 'approved')
  const approved = z.rezonings.filter((r) => r.stage === 'approved')
  const zoningDate = meta.releases.pluto.source_dates.zoning
  return (
    <section id="zoning" aria-labelledby="zoning-h">
      <h2 id="zoning-h">Zoning changes</h2>
      <p className="lede">
        {pending.length === 0 && approved.length === 0
          ? `No rezonings here have been filed or approved since ${meta.rezonings.since.slice(0, 4)}.`
          : `${pending.length} ${pending.length === 1 ? 'rezoning is' : 'rezonings are'} proposed here, and ${approved.length} ${approved.length === 1 ? 'was' : 'were'} approved since ${meta.rezonings.since.slice(0, 4)}.`}
      </p>
      <p className="explain">
        A rezoning changes how much floor area lots are allowed, which changes "Room to grow." Our allowed figures use
        zoning as of {fmtDate(zoningDate)}; rezonings approved after that aren't in them yet.
      </p>
      {z.fast_track && (
        <p className="callout">
          <FastTrackNote meta={meta} />
        </p>
      )}
      {pending.length > 0 && (
        <>
          <h3>Proposed</h3>
          <ul className="rezonings">
            {pending.map((r) => (
              <RezoningItem key={r.id} r={r} meta={meta} />
            ))}
          </ul>
        </>
      )}
      {approved.length > 0 && (
        <>
          <h3>Approved since {meta.rezonings.since.slice(0, 4)}</h3>
          <ul className="rezonings">
            {approved.map((r) => (
              <RezoningItem key={r.id} r={r} meta={meta} />
            ))}
          </ul>
        </>
      )}
      <GapsNote>
        <li>Only zoning map changes (rezonings). Citywide text changes like City of Yes, and special permits, aren't listed.</li>
        <li>Lot counts are the lots City Planning lists for each application; a rezoning can also cover streets and parks.</li>
        <li>A proposed rezoning can change or be withdrawn before a vote. Filed applications may sit for years.</li>
        <li>Most new buildings don't need a rezoning, so this isn't a list of what's coming (see "Coming soon").</li>
      </GapsNote>
      <Source>
        Source: NYC Department of City Planning, Zoning Application Portal (pulled {fmtDate(meta.sources.zap?.pulled_at)}).
        Fast Track districts:{' '}
        <a href={meta.fast_track.source} target="_blank" rel="noreferrer">
          Mayor's Office, {fmtDate(meta.fast_track.announced)}
        </a>
        .
      </Source>
    </section>
  )
}
