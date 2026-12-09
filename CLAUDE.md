# NYC Housing Near You — Project Instructions

## What we're building
A public, free dashboard that shows NYC residents (and anyone curious) how housing is changing in their neighborhood and near a specific address:

1. **Built** — net new housing units completed over time (2010 → present).
2. **Pipeline** — what's permitted, under construction, or recently filed ("coming soon").
3. **Capacity** — how much of the residential floor area zoning allows has actually been built (% of allowed FAR built).
4. **Underused lots** — vacant land, parking lots, and low-rise commercial/warehouse lots where housing is allowed.
5. **Address lookup** — type an address → see what's coming nearby and what zoning allows on and around that lot.

The audience is residents, not real estate professionals. Every number on screen should be explainable in one plain sentence.

## Read these before doing work
- `docs/data-sources.md` — every dataset, its ID/endpoint, refresh cadence, and known quirks.
- `docs/methodology.md` — exact definitions for every metric we show. **Code must match this doc.** If you change a calculation, update the doc in the same change.
- `docs/decisions.md` — decisions already made (don't relitigate) and open technical decisions (propose, don't silently pick).
- `docs/reference/` — field summaries (`housing-db-fields.md`, `pluto-fields.md`, `dobnow-fields.md`) plus the original data dictionaries. Check a field here before using it.

## Product principles
- **Units, not filings.** Residents care about homes gained/lost, not application counts. Net units = new + alterations − demolitions.
- **Neighborhood first, lot second.** Aggregate by NTA (2020 Neighborhood Tabulation Areas). Lot-level detail is for the address view.
- **Honest about gaps.** Every layer has a visible "What this doesn't show" note. Required acknowledgements are listed in `docs/methodology.md` — they must appear in the UI.
- **Floor area ≠ units.** Capacity is expressed as % of allowed floor area built. Never convert it to a unit count in the UI without an explicit, labeled assumption.
- **Not legal advice.** Any zoning output carries a disclaimer that it's an estimate, not a zoning determination.
- **Open method.** Methodology is published alongside the dashboard.

## Differentiation (keep scope honest)
CityTracker (citytracker.ai) already does filing-level search, alerts, ACRIS sales, HPD violations, and company directories for professionals. **Don't build those.** Our value is neighborhood aggregates over time, built-vs-allowed capacity, underused-lot inventory, and resident-friendly explanation.

## Hosting (decided, see D11 in docs/decisions.md)
- **Vercel free (Hobby) plan** hosts the site, the precomputed neighborhood data, and the geocoder proxy function.
- **Cloudflare R2** hosts the PMTiles map tiles. The browser fetches tiles straight from R2; never route tiles through Vercel or store them in Vercel Blob.
- **GitHub Actions** runs data refreshes and triggers deploys.
- Design for this: keep the site static, keep tiles small (only display fields), version tile filenames, and keep secrets in GitHub/Vercel environment settings.
- Vercel Hobby is non-commercial only. Flag it if a feature would change that (ads, paid tiers, sponsorship).

## How to work in this repo
- **Technical decisions:** when a choice is listed as open in `docs/decisions.md`, propose 2–3 options with tradeoffs and a recommendation, then wait for my answer. Record the outcome as a new entry in `docs/decisions.md`.
- **Data first:** before writing transforms against a dataset, pull a small sample and check the actual column names against the data dictionary. Dataset IDs marked `VERIFY` in `docs/data-sources.md` must be confirmed before use.
- **Join key is BBL** (10-digit borough-block-lot, zero-padded string — never an integer). BIN for building-level joins. Watch condo BBLs (lot numbers 7501+ are condo billing lots).
- **Coordinate systems:** source data is often EPSG:2263 (NY State Plane, feet). Store and serve in EPSG:4326 / web tiles in 3857. Do distance math in 2263 or a projected CRS, not lat/lon degrees.
- **Keep raw data immutable.** Raw downloads go in `data/raw/` (gitignored), with the pull date in the filename or a manifest. Transforms write to `data/processed/`. Never hand-edit data.
- **Reproducible pipeline:** every dataset should be refreshable with one command. Log row counts and pull dates on each run.
- **Small, reviewable steps.** Prefer a working vertical slice (one neighborhood, end to end) over building every layer half-way.
- **Tests:** unit-test metric calculations against hand-computed examples for a few known lots/NTAs. Add a sanity check that citywide totals roughly match DCP's published Housing Database summaries.
- **Secrets:** API keys (Socrata app token, NYC API Portal / Geoclient key) live in `.env`, never committed. Keep `.env.example` up to date.

## Roadmap
- **Phase 0 — Setup:** choose stack (see open decisions), scaffold repo, `.env.example`, data download scripts for Housing Database, MapPLUTO, NTA boundaries.
- **Phase 1 — Vertical slice:** one NTA end to end: built-over-time chart, pipeline list, % FAR built, underused lots, on a map. Validate numbers by hand.
- **Phase 2 — Citywide:** all NTAs, vector tiles for lots, neighborhood comparison/ranking view.
- **Phase 3 — Address lookup:** geocode → BBL → lot zoning summary + pipeline within a radius.
- **Phase 4 — Freshness:** scheduled DOB NOW pulls layered as "recent, not yet verified"; ZAP rezonings layer; HPD affordable layer; combined zoning lots and air rights from ACRIS (D24).
- **Phase 5 — Polish & publish:** methodology page, acknowledgements, accessibility, performance, hosting.

## Commands
Stack: Python + DuckDB pipeline (`pipeline/`), React + Vite + TypeScript site (`web/`). See D12–D15.
- Install: `make install`
- Pull raw data: `make pull` (or `make pull DATASETS="pluto nta"`)
- Build processed data: `make build` (writes `data/processed/` and `web/public/data/`)
- Build tiles: `make tiles` (MapPLUTO → tippecanoe → `lots-<pluto>-s<schema>.pmtiles` + per-block lot detail files on R2; only needed for a new PLUTO release or a lot-field change)
- Refresh ACRIS zoning-lot documents: `make acris` (pulls from Open Data, updates the R2 copy the deploy reads; also runs monthly in GitHub Actions)
- Run dev server: `make dev`
- Test: `make test`
