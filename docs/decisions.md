# Decisions

Format: one entry per decision. Add new entries at the bottom of the relevant section. When an open decision is settled, move it to "Decided" with the date and reasoning.

## Decided

**D1 — Capacity metric is % of allowed FAR built** (2026-12-05)
Floor area, not units. Avoids invented unit-size assumptions. Acknowledged in the UI that floor area ≠ homes.

**D2 — Underused lots are a separate measure** (2026-12-05)
Vacant, parking, and low-rise commercial/warehouse lots where housing is allowed get their own inventory, distinct from the capacity %. Rules in methodology.md §4.

**D3 — "Coming soon" uses permits/filings, with gaps acknowledged** (2026-12-05)
Housing Database pipeline + recent DOB NOW filings. As-of-right projects invisible before DOB filing; permit ≠ construction start.

**D4 — Regular DOB NOW pulls** (2026-12-05)
Scheduled pulls layered as "recent, not yet verified" on top of the semiannual Housing Database. Cadence: see open decision O5.

**D5 — Acknowledge data limits in the UI** (2026-12-05)
Informal housing, geocoding failures, approximate neighborhood boundaries, not legal advice. Full list in methodology.md.

**D6 — Neighborhood unit = 2020 NTA** (2026-12-05)

**D7 — Don't duplicate CityTracker** (2026-12-05)
No filing-level search, alerts, ACRIS sales, violations, or company directories. Focus on neighborhood aggregates, capacity, underused lots, resident-friendly explanation.

**D8 — Capacity uses PLUTO's ResidFAR and AffResFAR** (2026-12-06)
PLUTO 26v3 publishes both the standard and affordable-housing maximum FAR. Headline = % of standard max built; secondary = extra room with affordable housing. No custom City of Yes calculation for launch.

**D9 — Underused-lot categories use specific building classes** (2026-12-06)
Vacant (V0–V3, V9), surface parking (G6, G7, Z2, RP), garages (G1, shown separately), low-rise warehouses (E*), low-rise retail/auto (K1, K5, K6, K8, G2–G5, G8, GU, GW). Government vacant sites (V4–V8) excluded. Rules in methodology.md §4.

**D10 — Build from major PLUTO releases** (2026-12-06)
Monthly minor releases don't refresh `AffResFAR`, `TrnstZone` or the MIH flags, so mixing them can leave affordable FAR out of step with `ResidFAR`. Use quarterly major releases (26v1, 26v2, 26v3…) and record the version plus source-data dates on the site.

**D11 — Hosting: Vercel (free Hobby) for the site + Cloudflare R2 for map tiles** (2026-12-08)
- **Vercel Hobby:** static site, neighborhood data files, and the geocoder proxy (Vercel Function; Geoclient key stored as a Vercel environment variable). Limits that matter (checked Dec 2026): 100 GB Fast Data Transfer/month, 1M function invocations/month, 2 cron jobs.
- **Cloudflare R2:** the PMTiles file(s). R2 doesn't charge for downloads (egress), which is what map tiles generate. The browser loads tiles directly from R2 with HTTP range requests; Vercel never serves them. Needs a CORS rule on the bucket allowing GET/HEAD with the `Range` header from the site's domain(s), including Vercel preview URLs.
- **Why not Vercel Blob for tiles:** Hobby Blob includes only 1 GB storage and 10 GB downloads/month; blobs over 512 MB aren't cached; and going over a Hobby limit pauses the feature for up to 30 days instead of billing. The map could go dark right when the project gets attention. Fine for a low-traffic prototype only.
- **Refreshes run on GitHub Actions** (not Vercel cron): pull data → rebuild processed files → upload new PMTiles to R2 (when PLUTO changes) → trigger a Vercel deploy (deploy hook or git push). Secrets: Socrata token, R2 access keys, Vercel deploy hook.
- **Keep tiles lean:** only fields the map displays go in the tiles (BBL, category/color fields, % built). Full lot details load from a separate per-lot lookup when someone clicks.
- **Version tile files** (e.g. `lots-26v3.pmtiles`) so a new upload never breaks the live site mid-deploy; the site points at the current filename.
- **Non-commercial condition:** Vercel Hobby is non-commercial only (no financial gain for anyone involved: no ads, paid features, sponsorship, or building it as paid work). If that changes, move to Vercel Pro or Cloudflare Pages.
- Re-check both providers' free-tier limits before launch; they change.

**D12 — Data pipeline: Python + DuckDB (spatial extension)** (2026-12-08)
Resolves O2. Transforms run in Python with DuckDB for joins, aggregation and spatial work (lot → NTA), writing Parquet/GeoParquet and JSON. No database server. pytest for metric tests. Runs in GitHub Actions. Revisit PostGIS only if live spatial queries become necessary.

**D13 — Frontend: React + Vite + TypeScript, static build** (2026-12-08)
Resolves O3. Chosen for its ecosystem (mature MapLibre wrappers), easy static deploy to Vercel, and familiarity to contributors.

**D14 — Architecture: static-first, MapLibre GL + PMTiles** (2026-12-08)
Resolves O1 and O4. The pipeline precomputes neighborhood JSON, per-block lot lookup files, and compact point files (pipeline projects, underused lots) with NY State Plane coordinates. "Near this address" runs in the browser: the geocoder function returns BBL + coordinates, then the browser filters the point files by distance (Euclidean in EPSG:2263 feet). Lot tiles are PMTiles on R2, drawn with MapLibre GL. Revisit (add a database) only if a feature needs ad-hoc queries over all lots.

**D15 — Charts: Recharts** (2026-12-08)
Resolves O9. Native React components; easiest to wire chart interactions to the map. Restyle the defaults and add a data table under each chart for screen readers.

**D16 — Capacity excludes non-housing lots with no land-use code** (2026-12-08)
`BldgClass` Z7 (easements), Z9 (miscellaneous; includes federal park land, co-op grounds, DOT sites) and Y5 are excluded from capacity totals. R0 and other condo billing lots stay in. Found during Greenpoint hand validation. See methodology.md §3.

**D17 — Recent DOB NOW filings: which job types count** (2026-12-08)
Keep `New Building`, `ALT-CO - New Building with Existing Elements to Remain`, `Alteration CO`, `Full Demolition`. Drop plain `Alteration` (its unit fields are unreliable) and `No Work`. See methodology.md §2 and dobnow-fields.md.

**D18 — Basemap: OpenFreeMap for now** (2026-12-08)
Resolves O11. Positron style from `tiles.openfreemap.org` (free, no key). Revisit before launch: if reliability matters, self-host a Protomaps NYC extract on R2.

**D19 — Deploys run on GitHub Actions with prebuilt output** (2026-12-08)
GitHub Actions pulls raw data, runs the pipeline and tests, builds the site, and deploys the prebuilt `web/dist` to Vercel with the Vercel CLI (`vercel deploy --prebuilt`). Generated data is never committed to git. Vercel's own Git integration doesn't build (it would have no data); refines D11, which mentioned a deploy hook. Secrets: `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` (plus `SOCRATA_APP_TOKEN`, optional). Raw downloads are cached between runs for up to a week.

**D20 — Weekly data refresh** (2026-12-08)
Resolves O5. The deploy workflow runs every Monday (GitHub Actions cron) and re-downloads everything, since the raw-data cache is keyed by ISO week. DOB NOW recent filings are the part that changes; the Housing Database and PLUTO change only with new releases.

**D21 — Address lookup: Geoclient via a Vercel function; lot details on R2** (2026-12-08)
Resolves O7, following D11 and D14 and the Geoclient key set up for the project.
- **Geocoder:** NYC Geoclient v2 `search.json`, called from a Vercel function (`web/api/geocode.ts`) so the key stays server-side. Results cached a day at Vercel's CDN. The function doesn't log or store addresses.
- **Lot details:** precomputed per lot from PLUTO + §3 formulas, in ~1,900 gzip JSON files grouped by tax block (borough + block ÷ 20), on **R2** next to the lot tiles, under the same versioned prefix (`lots-<pluto>-s<schema>/`). They're 426 MB raw (33 MB gzipped), too big for the static site, and they change only with a PLUTO release, like the tiles.
- **Nearby:** weekly-changing points (Housing Database pipeline, recent DOB NOW filings, underused lots) in 1-mile State Plane grid files on the site (`/data/near/X_Y.json`, ~9 MB total). The browser loads the cells around the address and filters by straight-line distance in feet.
- Local dev: Vite serves the same function, reading the key from the root `.env`.

**D22 — Wide-street adjustment to allowed floor area** (2026-12-08)
Resolves O8. Prompted by 324 Stanhope St reading 105% built: PLUTO's `ResidFAR` for R6, R7-1, R7-2 and R8 is the height-factor maximum, but Quality Housing buildings within 100 ft of a wide street (75 ft+) may build more (R6 3.00 vs 2.43). DOB filings confirmed new buildings near wide streets routinely use it.
- **Chosen:** street-width adjustment from the Digital City Map (`g6zj-tzgn`), blended by the share of the lot within 100 ft of a wide street. Rules in methodology §3.
- **Rejected:** assuming every lot is on a wide street (overstates room to grow on mid-block lots, where R6 Quality Housing is 2.20), and keeping `ResidFAR` with only a wording fix (left about a quarter of allowed floor area understated).
- Cost: the build now needs the MapPLUTO polygons (~150 MB, already in the weekly cache for tiles) and the street centerlines (~33 MB); the spatial step takes ~10 s.

**D23 — Zoning changes layer; affordable data only to explain capacity** (2026-12-09)
Per the user: stay focused on building capacity and limits. Phase 4's affordable layer is limited to explaining when a building may use the affordable-housing limit (from the Housing Database's `HPDAffrdbl`, no new dataset). New "Zoning changes" section (methodology §6): ZAP zoning map amendments in review, filed, or approved since 2021, flagged when approved after PLUTO's zoning date; plus Affordable Housing Fast Track labels on the 12 community districts DCP named 2026-10-01. ZAP and the Fast Track list are weekly/yearly data, so they go in the site data (neighborhood files, nearby grid), not the R2 lot files. No map layer yet.

## Open — propose options, then ask

**O1 — Overall architecture** → decided, see D14.
Mostly static (precomputed data + tiles served from a CDN) vs. app with a live database/API.
_Lean:_ static-first. Precompute NTA aggregates and lot tiles in a build pipeline; only the address lookup needs a live call (geocoder). Cheapest to host, fastest to load.

**O2 — Data pipeline language & storage** → decided, see D12.

~~**O2 — Data pipeline language & storage**~~
Options: Python (pandas/geopandas + DuckDB with spatial extension), Python + PostGIS, or Node.
_Lean:_ Python + DuckDB (spatial) for transforms; outputs as Parquet/GeoParquet + JSON. Revisit PostGIS if we need live spatial queries.

**O3 — Frontend framework** → decided, see D13.

~~**O3 — Frontend framework**~~
Options: plain Vite + TypeScript, React (Vite), SvelteKit, Next.js.
_Lean:_ React or SvelteKit with Vite; static export.

**O4 — Map library & tiles** → decided, see D14.
Options: MapLibre GL JS + PMTiles (built with tippecanoe), Mapbox GL (paid), deck.gl, Leaflet (too slow for 858k lots).
_Lean:_ MapLibre + PMTiles — free, no tile server, handles all lots.

**O5 — DOB NOW refresh cadence & mechanism** → decided, see D20.

~~**O5 — DOB NOW refresh cadence & mechanism**~~
Options: daily vs. weekly; GitHub Actions cron vs. other scheduler.
_Lean:_ weekly GitHub Actions job that pulls, transforms, and redeploys.

**O6 — Hosting** → decided, see D11.

**O7 — Geocoder & how address lookup runs** → decided, see D21.

~~**O7 — Geocoder & how address lookup runs**~~
Geoclient vs. Geoservice; called from the browser (key exposed) vs. a small serverless proxy (key hidden, can cache).
_Lean:_ serverless proxy as a Vercel Function (per D11), with caching; nearby-pipeline query done client-side against a precomputed points file, or in the function.

**O8 — Wide/narrow street adjustment** → decided, see D22.

**O9 — Charts library** → decided, see D15.
Options: Observable Plot, Vega-Lite, Recharts, ECharts.

**O11 — Basemap** → decided, see D18.

~~**O11 — Basemap**~~ (new, 2026-12-08)
The map needs a background street map. Phase 1 uses **OpenFreeMap** (`tiles.openfreemap.org`, Positron style): free, no API key, no usage limits stated, OpenStreetMap data. Alternatives: Protomaps basemap PMTiles self-hosted on R2 (no third-party dependency, ~100 MB+ NYC extract to host); MapTiler/Stadia free tiers (need a key, have usage caps). _Lean:_ keep OpenFreeMap for now; move to a self-hosted Protomaps extract on R2 before launch if reliability matters. **Needs your confirmation.**

**O12 — Combined zoning lots and air rights (planned, Phase 4)** (new, 2026-12-09)
Zoning applies to the zoning lot, which can be several tax lots, and floor area can move between them; PLUTO and our §3 figures are per tax lot. Plan, from ACRIS on Open Data (Real Property Master `bnx9-e6tj`, Legals `8h5j-fqxa`; checked 2026-12-09: doc types `ZONE` zoning lot description 47,013 docs, `DEVR` development rights 1,250, `AIRRIGHT` 66):
1. Pull those documents and their lot lists in the weekly refresh.
2. Keep documents covering more than one tax lot; later documents replace earlier ones for the same lots. Map old BBLs to current ones (mergers, apportionments, condo billing lots 7501+); report what doesn't match.
3. Compute % built over the whole combined site; the lot page says "part of a combined zoning lot with …". Neighborhood totals barely change (they already sum lots).
4. Drop lots whose floor area went to a neighbor from the underused list — likely the main benefit.
5. Hand-check known combined sites; tests; methodology §3/§4 and a decision entry.
Limits: documents say which lots are combined, not how much floor area moved; older combinations may not be recorded electronically. Uses ACRIS for capacity only, not sales or filing search (CityTracker's ground). Note: 324 Stanhope St has a single-lot `ZONE` document (2016), so this wouldn't change it.

**O10 — Analytics / privacy**
Whether to log address searches at all. _Lean:_ no address logging; privacy-friendly page analytics only.
