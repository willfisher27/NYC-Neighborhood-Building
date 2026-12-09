import { fmtInt, fmtPct, fmtSqft } from '../format'
import type { Meta, Neighborhood } from '../types'
import { GapsNote, Source } from './Common'

export function Capacity({ n, meta, citywidePct }: { n: Neighborhood; meta: Meta; citywidePct: number }) {
  const c = n.capacity
  const pct = c.pct_built_std
  if (pct == null || !c.allowed_std_area) {
    return (
      <section id="capacity" aria-labelledby="capacity-h">
        <h2 id="capacity-h">Room to grow</h2>
        <p>Zoning doesn't allow housing on enough lots here to measure this.</p>
      </section>
    )
  }
  const fill = Math.min(pct, 1)
  const unused = Math.max((c.allowed_std_area ?? 0) - (c.built_area ?? 0), 0)

  return (
    <section id="capacity" aria-labelledby="capacity-h">
      <h2 id="capacity-h">Room to grow</h2>
      <p className="lede">
        {n.name} has built <strong>{fmtPct(pct)}</strong> of the floor area its zoning allows.
      </p>
      <p className="explain">
        We add up the floor area of every building on lots where housing is allowed, and compare it with the most
        floor area zoning lets those lots have. Citywide the figure is {fmtPct(citywidePct)}.
        {pct > 1 && ' Over 100% means many buildings here are bigger than today’s zoning would allow, usually because they were built before the current rules.'}
      </p>

      <div className="meter" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct * 100)} aria-label="Share of allowed floor area built">
        <div className="meter-fill" style={{ width: `${fill * 100}%` }} />
      </div>
      <div className="meter-labels">
        <span>Built: {fmtSqft(c.built_area)}</span>
        <span>Allowed: {fmtSqft(c.allowed_std_area)}</span>
      </div>

      <div className="stat-row">
        <div className="stat">
          <span className="stat-label">Unbuilt floor area allowed</span>
          <span className="stat-value">{fmtSqft(unused)}</span>
          <span className="stat-sub">across {fmtInt(c.eligible_lots)} lots</span>
        </div>
        {c.extra_aff_pct != null && c.extra_aff_pct > 0.0005 && (
          <div className="stat">
            <span className="stat-label">With affordable housing</span>
            <span className="stat-value">+{fmtPct(c.extra_aff_pct, c.extra_aff_pct < 0.1 ? 1 : 0)}</span>
            <span className="stat-sub">more floor area allowed</span>
          </div>
        )}
      </div>
      {c.extra_aff_pct != null && c.extra_aff_pct > 0.0005 && (
        <p className="explain">
          Buildings that include affordable homes may build up to {fmtPct(c.extra_aff_pct, c.extra_aff_pct < 0.1 ? 1 : 0)} more
          floor area under the City of Yes rules. Counting that bonus, {n.name} has built {fmtPct(c.pct_built_aff)} of what's allowed.
        </p>
      )}

      <GapsNote>
        <li>
          <strong>Floor area isn't homes.</strong> How many apartments fit depends on unit sizes, building design and other
          zoning rules, so we don't convert this into a number of homes.
        </li>
        <li>
          The allowed figure is a ceiling. In R6–R8 districts it uses whichever building type allows more, including the
          higher limit near streets 75 ft or wider; real buildings often can't reach it because of height and setback rules.
        </li>
        <li>
          Landmarks and historic districts are included, but building there is harder: {fmtInt(c.flag_landmark)} landmark
          lots and {fmtInt(c.flag_histdist)} lots in historic districts here.
        </li>
        <li>
          Lots split between zoning districts use the district covering most of the lot ({fmtInt(c.flag_splitzone)} lots).
          {c.partly_residential_lots ? ` ${fmtInt(c.partly_residential_lots)} lots where housing is allowed on only part of the lot are left out.` : ''}
        </li>
        <li>Parks, cemeteries, transportation and utility sites, and NYCHA developments are left out.</li>
        <li>
          Rezonings approved after {meta.releases.pluto.source_dates.zoning} aren't reflected yet; see{' '}
          <a href="#zoning">Zoning changes</a>.
        </li>
        <li>Lots combined into one zoning lot, or that sold unused floor area to a neighbor, are counted lot by lot.</li>
        <li><strong>Not legal advice.</strong> These are estimates, not a zoning determination. Check ZoLa or a professional before acting.</li>
      </GapsNote>
      <Source>
        Source: NYC Department of City Planning, PLUTO {meta.releases.pluto.version} (zoning as of{' '}
        {meta.releases.pluto.source_dates.zoning}; building data as of {meta.releases.pluto.source_dates.dof_tax_data}).
        Allowed area = maximum residential FAR × lot area.
      </Source>
    </section>
  )
}
