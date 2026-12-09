import { fmtDate } from '../format'
import type { Meta } from '../types'

const REPO = 'https://github.com/willfisher27/NYC-Neighborhood-Building'

/** The eight required acknowledgements from docs/methodology.md, plus data dates. */
export function Acknowledgements({ meta }: { meta: Meta }) {
  const p = meta.releases.pluto
  const h = meta.releases.housingdb
  return (
    <footer className="site-footer" id="about">
      <h2>About this data</h2>
      <ol className="acks">
        <li>
          <strong>Floor area isn't homes.</strong> "Room to grow" measures floor area. How many homes fit depends on unit
          sizes, building design and other zoning rules.
        </li>
        <li>
          <strong>"Coming soon" has gaps.</strong> Projects that don't need public review don't appear until they file
          with the Buildings Department. A permit doesn't mean construction has started, and some permitted projects stall.
        </li>
        <li>
          <strong>Recent filings are unverified.</strong> "Recent filings" come straight from the Buildings Department
          (DOB NOW), are applicant-reported, and are newer than City Planning's last review. They're shown separately
          and not added to City Planning's totals.
        </li>
        <li>
          <strong>Informal housing isn't counted.</strong> Illegal conversions and unpermitted units, like some basement
          apartments, aren't in the data.
        </li>
        <li>
          <strong>Address matching can fail.</strong> Some addresses, especially hyphenated Queens addresses and condos,
          may not match. If yours doesn't, try adding the ZIP code, or pick from the "did you mean" list.
        </li>
        <li>
          <strong>Neighborhood boundaries are approximate.</strong> We use City Planning's 2020 Neighborhood Tabulation
          Areas, a statistical geography that may not match how residents define their neighborhood.
        </li>
        <li>
          <strong>Not legal advice.</strong> Zoning figures are estimates, not a zoning determination. Check{' '}
          <a href="https://zola.planning.nyc.gov/">ZoLa</a> or a professional before acting.
        </li>
        <li>
          <strong>Data dates.</strong>
          <ul>
            <li>
              Homes built and coming soon: City Planning Housing Database {h.version}, covering filings through{' '}
              {fmtDate(h.covers_through)}. Downloaded {fmtDate(meta.sources.housingdb?.pulled_at)}.
            </li>
            <li>
              Zoning and lots: City Planning PLUTO {p.version} — zoning as of {fmtDate(p.source_dates.zoning)}, building
              and tax data as of {fmtDate(p.source_dates.dof_tax_data)}. Downloaded {fmtDate(meta.sources.pluto?.pulled_at)}.
            </li>
            <li>
              Recent filings: Department of Buildings, DOB NOW job filings after {fmtDate(meta.releases.dobnow.filed_after)}.
              Downloaded {fmtDate(meta.sources.dobnow?.pulled_at)}; refreshed weekly.
            </li>
            <li>Neighborhoods: 2020 Neighborhood Tabulation Areas (NYC Open Data).</li>
          </ul>
        </li>
      </ol>
      <p>
        Every number here comes from public NYC Open Data. Read the full{' '}
        <a href={`${REPO}/blob/main/docs/methodology.md`}>methodology</a> or the{' '}
        <a href={REPO}>source code</a>. Page built {fmtDate(meta.built_at)}.
      </p>
    </footer>
  )
}
