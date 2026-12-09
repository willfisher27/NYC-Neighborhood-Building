# Data Sources

All NYC Open Data datasets are served via the Socrata API:
`https://data.cityofnewyork.us/resource/<id>.json` (SoQL: `$where`, `$select`, `$limit`, `$offset`, `$order`).
Use an app token (`X-App-Token` header) to avoid throttling. For large datasets, prefer the bulk CSV export:
`https://data.cityofnewyork.us/api/views/<id>/rows.csv?accessType=DOWNLOAD`.

IDs marked **VERIFY** came from memory or secondary sources — confirm on the dataset's Open Data page before using.

---

## 1. Built over time & pipeline

### DCP Housing Database (primary source)
- **What:** Every DOB-approved housing construction/demolition job (new buildings, major alterations, demolitions) filed or completed since 2010-01-01, cleaned, geocoded, and recoded by City Planning. Gives net Class A unit change, completions, permitted and pending units.
- **Refresh:** semiannual (end of Q2 and Q4). Latest release: **26Q2** (confirmed 2026-12-05). Next expected: 26Q4, around early 2027.
- **Where:** DCP Housing Database page — https://www.nyc.gov/site/planning/data-maps/open-data/dwn-housing-database.page (project-level files + data dictionary).
- **Aggregated versions on Open Data:**
  - By 2020 NTA: `kyz5-72x5` ✅ checked 2026-12-08. 262 rows (all 2020 NTAs). ⚠️ Columns are **mislabeled** `nta2010`/`ntaname2010` but hold 2020 codes (e.g. `BK0101` Greenpoint). Has `comp2010`…`comp2026`, `cenunits20`, `filed`, `approved`, `permitted`. Useful for the citywide sanity check.
  - By 2020 CDTA: `48dt-mn3z`
  - By 2024 City Council district: `szq8-b4uy`
  - Project-level file: `br6q-ssj3` ✅ confirmed 2026-12-05 (release 26Q2; standard version, inactive projects excluded; job status, Class A net units, and completion year columns present)
  - `uxt4-ugwr` (linked from the data dictionary xlsx) returns **404 Not Found** as of 2026-12-08. Retired; ignore it.
  - Field reference: `docs/reference/housing-db-fields.md` (from data dictionary rev. 9/2026, version 26q2.1)
- **DOB NOW jobs are in the file** ✅ checked 2026-12-08. 22,113 of 111,909 rows have DOB NOW job numbers stored as the 9-character base (e.g. `B00477856`, no `-I1` suffix). BIS jobs are 9-digit numbers. So the recent-filings layer can dedupe by base job number.
- **Checked 2026-12-08 (26Q2.1):** 111,909 rows, single `version` = `26Q2.1`. Latest `datefiled` 2026-06-29, `datelstupd` 2026-08-07. 7 rows have null `nta2020`. `bbl` is a 10-char string. `job_type` values: `New Building`, `Alteration`, `Demolition`.
- **Sanity check vs. the NTA aggregate (`kyz5-72x5`), 2026-12-08:** completions from the project-level file (`ClassANet` by `CompltYear`, status 5) match the aggregate's `compYYYY` columns exactly in most years. The only gaps (2017: −580, 2025: −36, 2026: −208) equal the `4. Partially Completed` jobs, which the aggregate counts as completed in their first-CO year and we show as pipeline (methodology §2). 2010 differs by 3 units. `pipeline/tests/test_sanity.py` checks this. Pipeline sums do **not** match: project-level status 1 = 81,294 net units vs aggregate `filed` = 57,743; status 3 = 104,396 vs `permitted` = 90,290. The aggregate likely drops older stalled filings (it also has an `inactive` column). Investigate before publishing pipeline totals; the automated sanity test should check completions only until this is explained.
- **Quirks:**
  - Administrative data; most fields are applicant-reported. DCP corrects some errors but not all.
  - Excludes illegal/informal conversions.
  - Hotels and Class B units are separated out — use Class A unit fields for housing counts.
  - Actual `job_status` strings in the API (2026-12-08) differ from the dictionary: `1. Filed Application`, `2. Approved Application`, `3. Permitted for Construction`, `4. Partially Completed Construction`, `5. Completed Construction`, `9. Withdrawn`. Match on the leading digit, not the full string.
  - The "standard" file still contains 9,957 `9. Withdrawn` rows; filter them out.

### DOB raw filings (freshness layer)
DOB is mid-migration from BIS to DOB NOW, so the full picture needs both systems.
- **DOB NOW: Build – Job Application Filings:** `w9ak-ipjd` (DOB NOW jobs only; excludes electrical, elevator, LAA). Field reference: `docs/reference/dobnow-fields.md` (from dictionary rev. 1.1, 2025-08).
  - ✅ Checked 2026-12-08. The API has columns the dictionary lacks: **`job_type`**, **`bbl`**, `approved_date`, `signoff_date`, `latitude`, `longitude`, `nta`, `job_description`, `owner_type`, `filing_review_type`. API field names are snake_case (`job_filing_number`, `filing_status`, `existing_dwelling_units`, `proposed_dwelling_units`, `request_legalization`, `current_status_date`, `filing_date`, `first_permit_date`).
  - `job_type` values: `Alteration` (834k), `New Building` (60k), `Alteration CO` (54k), `No Work`, `ALT-CO - New Building with Existing Elements to Remain` (17k), `Full Demolition` (8k).
  - `bbl` is present (10-char string, condo billing lots included). Borough is a full name (`Brooklyn`), not a code.
  - `nta` holds 2020 NTA **names** (e.g. `Midtown-Times Square`), not codes. Map name → code via the 2020 NTA boundary file, or take the NTA from the PLUTO lot via BBL.
  - `request_legalization` is null on ~99.96% of rows (only ~420 Yes/No values).
  - `filing_status` values are very different from the dictionary. See `dobnow-fields.md` for the observed list and mapping.
- **DOB Job Application Filings (BIS legacy):** `ic3t-wcy2` ✅ exists (2026-12-08) (excludes DOB NOW jobs).
- **DOB Permit Issuance (BIS only):** `ipu4-2q9a`.
- **DOB NOW: Build – Approved Permits:** `rbx6-tga4` ✅ exists (2026-12-08); has `bbl`, `nta`, `latitude`/`longitude`.
- **DOB Certificates of Occupancy:** two datasets ✅ (2026-12-08): BIS `bs8b-p36w` ("DOB Certificate Of Occupancy"), DOB NOW `pkdm-hqz6` ("DOB NOW: Certificate of Occupancy", has `number_of_dwelling_units`, `bbl`).
- **Refresh:** daily. We pull DOB NOW on a schedule (see decisions.md).
- **Quirks:** unit counts are proposed/applicant-reported; one job can have multiple filings/amendments (dedupe by job number, keep latest); a permit doesn't mean construction started.

## 2. Coming soon (pre-permit)

### Zoning Application Portal (ZAP)
- **Project data:** `hgx4-8ukb` · **BBL file:** `2iga-a6mk` ✅ checked 2026-12-09: 33,014 projects, 135,938 project-lot rows, both updated 2026-11-05. Pipeline names `zap`, `zap_bbl`.
- **Fields used:** `actions` (semicolon list; `ZM` = zoning map amendment, can be null), `project_status` (Complete, Active, On-Hold, Withdrawn-Other, Terminated …), `public_status` (Completed, Filed, Noticed, In Public Review), `approval_date`, `certified_referred`, `app_filed_date`, `applicant_type` (`DCP` = City plan), `mih_flag` ('true'/'false'/null). In the BBL file, `bbl` is the validated current lot (can be a condo billing lot 750x); 1,152 rows have none.
- **Quirk:** `project_status = 'Active'` with `public_status = 'Completed'` and an `approval_date` is an approved project whose record isn't closed; we treat it as approved.
- **What:** Land use applications (ULURP, rezonings, special permits) since the 1970s, with status and affected lots.
- **Quirk:** only covers discretionary actions. As-of-right projects don't appear here.

### Zoning Map Amendments
- Part of DCP's Zoning GIS data (see §3). Shows adopted and proposed rezoning boundaries.

### ACRIS zoning lot documents
- **Real Property Master** `bnx9-e6tj` + **Real Property Legals** `8h5j-fqxa` ✅ checked 2026-12-09. Document control codes (`7isb-wh4c`): `ZONE` zoning lot description (47,013 docs), `DEVR` development rights (1,250), `AIRRIGHT` air rights (66). Pipeline name `acris_zoning`: the master filtered by doc type, then legals fetched 300 document IDs at a time (~160 requests, several minutes), one CSV row per document × lot. **Socrata throttles this pull from GitHub Actions** (503s and timeouts; it failed twice at 24+ minutes on 2026-12-09, while it takes ~5 minutes locally). So the weekly deploy reads a copy on R2 (`raw/acris_zoning.csv`), refreshed monthly by `.github/workflows/refresh-acris.yml` or by hand with `make acris`.
- **Fields used:** master `document_id`, `doc_type`, `recorded_datetime` (`document_date` has junk years like 0200, so it's only a fallback); legals `borough`, `block`, `lot`, `air_rights`, `partial_lot`.
- **Quirks:** most `ZONE` documents list a single lot (they're filed with new-building permits); ~17% list several. Lots can be old numbers (merged/apportioned since) or condo unit lots.

### Affordable Housing Fast Track districts
- 12 community districts named by DCP on 2026-10-01 under the Charter amendment approved November 2025; in effect 2027-01-01 for five years (next list Oct 2031). ✅ Checked 2026-12-09: the [Mayor's Office release](https://www.nyc.gov/mayors-office/news/2026/10/mamdani-administration-puts-12-neighborhoods-on-fast-track-for-a), NBC New York, 6sqft and amNY agree on the list. Hard-coded in `pipeline/nychousing/zoning_changes.py`; update when DCP issues a new list.

## 3. Zoning & capacity

### MapPLUTO / PLUTO
- **Also on Open Data (tabular, no polygons):** `64uk-42ks` ✅ checked 2026-12-08: version `26v3`, 858,312 rows, includes `residfar`, `affresfar`, `areasource`, `plutomapid`, `bbl`. Fine for aggregates (lot centroids via lat/lon); map tiles need the MapPLUTO polygons from the DCP download page.
- **What:** One record per tax lot (~858k lots): lot area, building area, built FAR, max residential/commercial/facility FAR, zoning districts, land use, building class, units, owner type, year built, etc.
- **Where:** https://www.nyc.gov/site/planning/data-maps/open-data/dwn-pluto-mappluto.page (download MapPLUTO shoreline-clipped for maps).
- ✅ **Polygons, checked 2026-12-08:** `https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/mappluto/nyc_mappluto_26v3_shp.zip` (150 MB shapefile, EPSG:2263, 856,677 polygons: `PLUTOMapID` 1 = 856,372, 3 = 305; no ID 2, as expected for the clipped file). `BBL` is a DOUBLE in the shapefile, so cast it to a 10-character string. Pipeline name `mappluto`; used by the build (wide-street rule, D22) and for tiles. Change `26v3` in the URL for a new release.
- **Refresh:** **major releases quarterly** (e.g. 26v3) update every field; **minor releases monthly** (e.g. 26v3.1) update zoning fields only: ZoneDist1–4, Overlay1–2, SPDist1–3, LtdHeight, SplitZone, ResidFAR, CommFAR, FacilFAR, ZoneMap, ZMCode, TaxMap, EDesigNum.
  - ⚠️ `AffResFAR`, `TrnstZone`, `MIHOption1–4` and `ManuFAR` are **not** in the minor-release list, so after a rezoning they may lag `ResidFAR` until the next major release. **Pin the build to major releases** (or, if using a minor release, note that affordable FAR may be stale for recently rezoned lots).
- **Current:** **26v3 (November 2026)** ✅ confirmed 2026-12-06. Source data dates in this release: zoning features 2026-09-30; DOF tax data (PTS/CAMA) 2026-10-26; tax map 2026-10-02; LPC landmarks 2026-06-18. Show these as "data as of" dates.
- **Field reference:** `docs/reference/pluto-fields.md` (from the 26v3 data dictionary and README).
- **City of Yes:** ✅ confirmed. The README says FAR values were updated for City of Yes in **25v2**, and 26v1 added `AffResFAR`, `TrnstZone`, `MIHOption1–4`, `ManuFAR`. Any release from 26v1 on works for us. The separate Transit Zone datasets aren't needed for capacity.
  - Optional sanity check: compare `ResidFAR`/`AffResFAR` for 3–5 lots (e.g. an R6, R7A, R5 near transit) against ZoLa.
- **Release notes / change history:** PLUTO README (keep in `docs/reference/`). Questions: DCPOpendata@planning.nyc.gov.
- **Change file:** `PLUTOChangeFileYYv#.#.csv` (in the MapPLUTO download) lists every field DCP corrected per lot, with old/new values and the reason.
- **Quirks:**
  - `ResidFAR`, `CommFAR`, `FacilFAR` use `ZoneDist1` only (fixed in 25v4). **`AffResFAR` and `ManuFAR` fall back to `ZoneDist2`→`3`→`4`** if `ZoneDist1` doesn't allow that use. So a split lot can have `ResidFAR = 0` but `AffResFAR > 0`.
  - For R2X, R3, R4 and C3, `ResidFAR` excludes the attic allowance (up to +20% for space under a pitched roof), so it slightly understates what's allowed there.
  - For R6, R7-1, R7-2, R8, R9, `ResidFAR` is the ideal-conditions max (upper bound). No wide/narrow street adjustment.
  - Condos: one record per billing lot (7501–7599).
  - `BldgArea = 0` can mean "not available" (if `NumBldgs > 0`) or "no building."
  - **No NTA field.** Spatial join needed.

### Zoning GIS data
- **What:** Zoning districts, special purpose districts and subdistricts, limited height districts, commercial overlays, zoning map amendments.
- **Refresh:** monthly. Latest known version: 202512.
- **Where:** DCP Zoning GIS data page / Open Data "Zoning GIS Data: Geodatabase".

### City of Yes supporting layers (optional now)
- **Greater Transit Zone:** `vhqf-adkz` · **Transit Zones:** `6ztr-wgff`. Only needed for map display; PLUTO's `TrnstZone` covers lot-level lookups.
- **Street width — Digital City Map street centerlines:** `g6zj-tzgn` ✅ checked 2026-12-08: 54,061 segments, updated 2024-05-03. Pipeline name `streets` (GeoJSON, EPSG:4326). `streetwidt` is the mapped width as text ('60', '>75', '~80', 'Unknown', 'n/a', '60-75'; 6,479 non-numeric). Also `feat_type` (Mapped_St, Not_mapped, Former_St) and `roadway_typ` (Surface_ST, Bridge, Viadct, Subsurfc, Walkway …). Used for the wide-street rule (D22, methodology §3).

### Landmarks & historic districts
- **Individual Landmark Sites:** `buis-pvji` ✅ (2026-12-08; has `bbl`, `nta2020`).
- **Historic Districts:** `xbvj-gfnw` ✅ exists (map view). **LPC building database:** `7mgd-s57w` ✅ exists (map view).
- PLUTO already carries `Landmark` and `HistDist`, which is all the flags need.

## 4. Affordable housing
- **HPD Affordable Housing Production by Building:** `hg8x-zxpr`
- **HPD Affordable Housing Production by Project:** `hq68-rnsi`
- **Quirk:** only counts units under the city's housing plans (2014+). Not all affordable housing, not NYCHA.

## 5. Geocoding (address lookup)
- **Geoclient API** (NYC API Portal, needs subscription key): `https://api.nyc.gov/geoclient/v2/...` — address/BBL/BIN/intersection → BBL, BIN, coordinates, districts. Rate limits apply; cache results.
  - ✅ Checked 2026-12-08: `search.json?input=<free text>` with header `Ocp-Apim-Subscription-Key`. Top-level `status` is `OK` or `REJECTED` (no match, or too vague, e.g. "Broadway"). Each result has `level`, `status` (`EXACT_MATCH` / `POSSIBLE_MATCH`), `request` (e.g. `address [...]`, `bbl [...]`) and `response` with `bbl`, `condominiumBillingBbl` (`0000000000` if not a condo), `buildingIdentificationNumber`, `latitude`, `longitude`, `xCoordinate`/`yCoordinate` (State Plane feet, zero-padded strings), `houseNumber`, `firstStreetNameNormalized`, `firstBoroughName`, `nta2020`.
  - Quirks seen: a missing borough gives one `POSSIBLE_MATCH` per borough; a typo gives nearby street names; some `POSSIBLE_MATCH`es have no `bbl`, or are bridges/malls (lot 9996/9999); a 10-digit BBL as input works; hyphenated Queens numbers (`109-20 71 Road`) work.
- **Geoservice API** (DCP): https://geoservice.planning.nyc.gov — REST access to all Geosupport functions (1A, 1B, 1E, AP, BL, BN). Needs registration.
- **Quirks:** Queens hyphenated house numbers (e.g. `109-20`), condo BBLs, addresses that resolve to a range. Plan for no-match handling and a "did you mean" fallback.

## 6. Boundaries
- **2020 NTAs** (Neighborhood Tabulation Areas) — primary "neighborhood" unit. Open Data `9nt8-h7nd` ✅ (2026-12-08): 262 NTAs, columns `nta2020`, `ntaname`, `ntaabbrev`, `ntatype`, `cdta2020`, `the_geom`. `ntatype` `0` = residential (197); non-residential (65): `5` Rikers Island, `6` special areas (Navy Yard, Sunnyside Yards, UN…), `7` cemeteries, `8` airports, `9` parks. Use `ntatype ≠ 0` to exclude non-residential NTAs from rankings.
- **Community Districts / CDTAs**, **City Council districts** — secondary views.
- Note: NYC has no official neighborhood boundaries; NTAs are the closest standard, and some residents won't recognize the names or lines.

## Reference / comparison
- MAS Available Air Rights map (unused development rights, citywide) — useful for sanity-checking capacity numbers.
- DCP Housing Production Snapshot (annual) — sanity-check citywide totals.
