# Methodology

This is the source of truth for every metric shown in the dashboard. Code must match it. Change both together.

## Geography
- **Neighborhood** = 2020 NTA.
  - Housing Database jobs: use the file's own `NTA2020` field.
  - PLUTO lots: PLUTO has **no NTA field**, so assign by spatial join of the lot point (`Latitude`/`Longitude`) to 2020 NTA boundaries (`9nt8-h7nd`). **Fallback** for lots with no coordinates or whose point falls outside every NTA (piers, shoreline): the NTA that most other lots in the same 2020 census tract (`BCT2020`) joined to. NTAs are built from whole tracts, so this is exact in practice. Lots still unassigned are left out of neighborhood totals; the build logs the count.
- Exclude park-cemetery-airport NTAs from rankings (they have almost no housing): `ntatype ≠ 0` in the NTA file (Rikers, special areas, cemeteries, airports, parks).

## 1. Built over time
- **Source:** DCP Housing Database (project-level).
- **Net units completed** in year Y = sum of Class A net unit change for jobs whose completion year = Y, across new buildings, alterations, and demolitions (demolitions are negative).
- Show by year, 2010 → latest release. Also show cumulative net change.
- **Comparing neighborhoods:** net units per 1,000 homes counted in the **2020 Census** (`cenunits20` from DCP's Housing Database NTA summary, `kyz5-72x5`). The 2020 NTA summary only carries a 2020 count, so the baseline already includes homes built 2010–2020; say "per 1,000 homes in 2020" in the UI. Pipeline comparisons use permitted + partly finished units (statuses 3–4) per 1,000 homes.

## 2. Pipeline ("coming soon")
Stages come straight from the Housing Database `Job_Status` values. The strings below are what the API returns (checked 2026-12-08, 26Q2.1); they differ from the data dictionary's labels (e.g. the dictionary says "2. Plan Examination"), so **code matches on the leading digit**. DOB statuses run A → X as jobs reach approval milestones.

| Job_Status value | Stage shown | DOB status | Plain-language meaning |
|---|---|---|---|
| `1. Filed Application` | Filed | A–G | Application submitted; review not yet started |
| `2. Approved Application` | Under review | H–P | DOB is reviewing plans; not yet approved |
| `3. Permitted for Construction` | Permitted | Q, R | Approved and allowed to start construction (may or may not have started) |
| `4. Partially Completed Construction` | Partly finished | U, X | New building or major alteration (NB/A1) with a Temporary CO, where under 80% of units are complete, in a building with 20+ units |
| `5. Completed Construction` | Built | U, X, or CO issued | Counts toward "Built." Demolitions: complete at status X, but DCP sets the completion date to the status Q date, since that's roughly when the building has to be vacated |
| `9. Withdrawn` | — | 3 | Withdrawn by the applicant. Hidden |

- Inactive projects are excluded from the standard project-level file (`br6q-ssj3`), but withdrawn jobs (`9.`) are still in it and must be filtered out.
- **Built over time uses `ClassANet` grouped by `CompltYear`** (DCP's year of `DateComplt`). Note that demolitions are dated at permit (status Q), not physical sign-off.
- **Permits per year** use `PermitYear` (status Q), per DCP's guidance.
- **Pipeline totals** = sum of `ClassANet` for statuses 1–4. Show statuses 1–2 ("filed / under review") separately from 3–4 ("permitted / partly finished"), since early-stage jobs are much less certain.
- **Partial Complete jobs:** the public file has no completed-units count (DCP's `classa_complt_pct` is internal). v1: count the whole job as pipeline and label it "partly finished." Optional approximation: treat `min(Units_CO, ClassAProp)` as already built, noting that `Units_CO` can include Class B and hotel units.
- **Neighborhood assignment:** use the file's own `NTA2020` field (assigned by DCP), not a spatial join.

- **Recent filings layer** (DOB NOW, `w9ak-ipjd`; field reference in `docs/reference/dobnow-fields.md`). Labeled **"Recent filings — not yet verified by City Planning."**
  1. **One row per job:** group by base job number (first 9 characters of `Job Filing Number`, e.g. `B00123456`). Only jobs whose **initial filing (`-I1`) was filed after the Housing Database cutoff** (2026-06-30 for 26Q2) count.
     - **Stage** comes from the `-I1` filing's status. Other suffixes (`-S#`, `-Z#`, `-Y#`, `-A#`…) are separate work-type filings with their own statuses, so "latest filing" doesn't reflect the job (checked 2026-12-08: a permitted job's newest filing was a follow-up still in plan review).
     - **Units** come from the latest *approved* post-approval amendment (`-P#` with status Approved / PAA Approved / permitted / CO / LOC issued), else from `-I1`. Unapproved amendments are ignored (example: an amendment in Objections claimed 106 units; the approved ones said 77).
  2. **Net units** = `Proposed Dwelling Units − Existing Dwelling Units` (cast from text; null existing = 0). Keep jobs where net units ≠ 0.
  3. **Job type:** API column `job_type` (not in the dictionary). Keep `New Building`, `ALT-CO - New Building with Existing Elements to Remain`, `Alteration CO` (alterations that change occupancy/units; the closest DOB NOW match to BIS A1) and `Full Demolition`. Drop `Alteration` (minor work, no new CO; its unit fields are unreliable, see `dobnow-fields.md`) and `No Work`. Combined with net units ≠ 0.
  4. **Exclude:** `Request Legalization = Yes` on the `-I1` or an approved amendment (legalizing existing units, not new construction), hidden statuses (see `dobnow-fields.md`; every "On Hold …" variant is matched by prefix), and completed jobs.
  5. **Avoid double-counting with the Housing Database:** the Housing Database includes DOB NOW jobs, stored as the 9-character base number (confirmed 2026-12-08). Drop any DOB NOW job whose base number appears in the Housing Database's `Job_Number` (with the filing-date rule in step 1 this should already be zero; it's a safeguard for the next release).
  6. **Stages:** map `filing_status` per the observed-values table in `dobnow-fields.md`. "Approved" sits inside "Under review" to match the Housing Database's stages. Completed DOB NOW jobs (CO/LOC issued, demolition signed off) are not pipeline; they enter "Built" only once City Planning includes them in a Housing Database release.
  7. **Neighborhood:** the `nta` field holds 2020 NTA names, not codes. Map name → `nta2020` code via the 2020 NTA file (`9nt8-h7nd`); if the name doesn't match, take the NTA from the PLUTO lot via `bbl`.
  8. **Units here are all dwelling units** (applicant-reported, not split into Class A/B), so this layer can include some hotel/SRO-type units the Housing Database would exclude. Say so in the layer note.
- **Pre-permit (optional layer):** ZAP projects in public review, shown as "Proposed rezonings / land use changes," not as unit counts.

## 3. Capacity: % of allowed floor area built
PLUTO (26v3) publishes two allowed-FAR figures per lot: `ResidFAR` (standard residences) and `AffResFAR` (with affordable housing, i.e. the City of Yes UAP maximum). We show both.

For each eligible lot:

```
std_FAR          = ResidFAR, raised for the wide-street rule below where it applies
allowed_std_area = std_FAR   × LotArea
allowed_aff_area = AffResFAR × LotArea      (if AffResFAR is null/0, fall back to std_FAR; if AffResFAR < std_FAR, use std_FAR)
built_area       = BldgArea                 (gross floor area of all buildings on the lot)
pct_built_std    = built_area / allowed_std_area
pct_built_aff    = built_area / allowed_aff_area
```

Neighborhood value (floor-area-weighted, not an average of lot percentages):
```
pct_built_NTA = Σ built_area / Σ allowed_area   (over eligible lots in the NTA)
```

**Wide-street rule (D22).** In R6, R7-1, R7-2 and R8, PLUTO's `ResidFAR` is the height-factor maximum (sky exposure plane buildings, ZR 23-732). The same districts also allow Quality Housing buildings, whose maximum in ZR 23-22 (as amended 12/5/2024) depends on the street: a higher figure "for zoning lots, or portions thereof, located within 100 feet of a wide street," where a wide street is 75 ft or more (ZR 12-10). We use whichever option allows more:

| PLUTO `ResidFAR` (district) | Quality Housing, narrow street | Quality Housing, within 100 ft of a wide street |
|---|---|---|
| 2.43 (R6) | 2.20 | 3.00 |
| 3.44 (R7-1, R7-2) | 3.44 | 4.00 |
| 6.02 (R8) | 6.02 | 7.20 |

```
wide_frac = share of the lot's area within 100 ft of a wide street's street line
std_FAR   = max(ResidFAR, wide_frac × wide + (1 − wide_frac) × narrow)
```
- Applies to lots whose `ResidFAR` is 2.43, 3.44 or 6.02 and whose residential district (the part after `/` for mixed districts like `M1-2/R6`) has no contextual letter suffix (A, B, D, F, X). This covers commercial districts that use these rules, such as C4-3 (R6) or C6-2 (R8). Contextual districts (R6A, R8A, C6-2A …) have one maximum regardless of street, which `ResidFAR` already gives. R9 and R10 have no street distinction.
- Street widths come from the Digital City Map (`g6zj-tzgn`, mapped width `streetwidt`). The street line is the centerline buffered by half the mapped width; the reach is that plus 100 ft, measured against MapPLUTO lot polygons in EPSG:2263. Widths are text: we take the smallest number in it ("60-75" → 60) and treat anything with "<" or no number (n/a, Unknown) as narrow, so the limit is only raised when the map shows a wide street. Bridges, viaducts, tunnels, walkways and stairs don't count.
- Checked 2026-12-08 against DOB-approved zoning floor area (job filings `ic3t-wcy2`) for 2,008 single new buildings completed since 2015 on R6, R7-1, R7-2 and R8 lots: on R6 lots mostly near a wide street the median approved FAR was 2.99 (vs. 2.20 on narrow streets), and the share above our limit fell from 81% to 42%. About half of that remainder fits within `AffResFAR` (affordable bonuses); the rest is likely commercial or community-facility floor area, which DOB's figure includes, older bonuses, or filing errors.
- Not modeled: the R8 affordable/senior bonus near wide streets outside Mandatory Inclusionary Housing areas (8.64), the special wide-street rules for C5-3, C6-4 and C6-6, and street widths that differ from the mapped width.

**Headline figure:** % of the standard maximum (`std_FAR`). Secondary: "with affordable housing, zoning allows up to Y% more," from `AffResFAR`.

**Eligible lots:**
- `ResidFAR > 0` and `ZoneDist1 ≠ 'PARK'`
- `BldgArea` is known: exclude lots where `BldgArea = 0 AND NumBldgs > 0` (area not available) and `AreaSource = '0'`
- `LotArea > 0`

**Exclude** from totals: `LandUse` 07 (transportation & utility) and 09 (open space, including community gardens `QG` and park vacant lots `Q0`), cemeteries (`BldgClass Z8`), lots with no land-use code that aren't housing (`BldgClass` Z7 easements, Z9 miscellaneous, Y5; PLUTO leaves `LandUse` blank for R0, Y5, Z7, Z9 — Z9 includes federal park land, co-op grounds and DOT sites; R0 and other condo billing lots stay in), NYCHA (`OwnerName` starting `NYC HOUSING AUTHORITY`; checked 2026-12-08 in 26v3: 826 lots with exactly that name plus 2 variants with extra text, one with a double space, so match `^NYC\s+HOUSING AUTHORITY`), lots where `PLUTOMapID` isn't 1 (in PLUTO only, or underwater).

**Split lots where only a minor part allows housing:** PLUTO's `AffResFAR` falls back to `ZoneDist2–4` when `ZoneDist1` doesn't allow residential, but `ResidFAR` doesn't. Lots with `ResidFAR = 0 AND AffResFAR > 0` are excluded from capacity totals (housing is allowed on only part of the lot, and we can't tell how much) but counted in a "partly residential zoning" note.

**Flag, don't exclude:** landmarks (`Landmark` not null), historic districts (`HistDist` not null), limited height districts (`LtdHeight`), split-zone lots (`SplitZone = 'Y'`), `AreaSource = '5'` (floor area estimated from the main building only, so built area may be understated).

**Known limits (state on the methodology page):**
- Allowed FAR is based on `ZoneDist1` only (the district covering most of the lot). Split-zone lots are approximate.
- The wide-street rule uses mapped street widths; a lot's actual frontage, corner and through-lot rules can differ (see above).
- For R2X, R3, R4 and C3, `ResidFAR` leaves out the attic allowance (up to 20% more), so it slightly understates what's allowed in those low-density districts.
- Zoning reflects PLUTO's zoning source date (shown on the site). Recent rezonings may not be in yet, and `AffResFAR` only updates with major (quarterly) PLUTO releases.
- FAR figures exclude plaza/arcade bonuses and special-district rules.
- `BldgArea` is DOF's gross area, not zoning floor area as defined in ZR §12-10. Condos report net area. Commercial floor area counts toward "built."
- `LotArea` includes beds of mapped-but-unbuilt "paper streets."

- Over 100% on a single lot is not unusual: buildings from before current rules, affordable-housing bonuses (up to `AffResFAR`), and DOF gross area counting space that zoning floor area doesn't (checked against DOB filings: median +2%, a quarter of new buildings +15% or more) all push it up. So the lot page reads 95–110% as "built to about its zoning limit" (and still shows the figure); above 110% it gives these reasons. Neighborhood figures and the map keep the exact ratio, since the errors mostly cancel out across many lots.
- **Combined zoning lots (D24).** Zoning applies to the zoning lot, which can be several tax lots, and floor area can move between lots. We stay lot by lot for every figure, but group lots into **combined sites** from ACRIS property records (`bnx9-e6tj` documents of type `ZONE` zoning lot description, `DEVR` development rights, `AIRRIGHT` air rights, joined to their lots in `8h5j-fqxa`):
  - A `ZONE` document links its lots only if it is the most recent `ZONE` document for every lot it lists (a later description of any of them replaces it). `DEVR` and `AIRRIGHT` documents always link their lots. Only documents listing 2+ PLUTO lots count; linked lots are grouped transitively.
  - ACRIS lots are matched to PLUTO by BBL; condo unit lots (1001–6999) map to the block's billing lot (7501+) when the block has exactly one; others are dropped (logged).
  - Site figures: `site_pct = Σ built_area / Σ allowed_std_area` over the site's capacity-eligible lots.
  - Lot page: says the lot is combined with which lots and gives `site_pct`; when the lot alone reads over 110% but the site is at or under 110%, that is the explanation shown.
  - Documents say which lots are combined, not how much floor area moved, and older combinations may not be in ACRIS's electronic records.

**Lot map ("Room to grow"):** each lot polygon in the selected neighborhood (MapPLUTO, from zoom 13) is shaded by its own `pct_built_std`, binned: under 25%, 25–50%, 50–75%, 75–100%, at or over 100%. Darker means more of the allowed floor area is still unbuilt. Lots that aren't capacity-eligible (no housing allowed, parks, NYCHA, excluded uses, unknown area) are gray. Below zoom 13 the lots aren't drawn, since tiles at that zoom would have to drop lots.

**UI language:** "This neighborhood has built X% of the floor area its zoning allows." Never "X more homes could be built" without a labeled unit-size assumption.

## 4. Underused lots
Only lots where housing is allowed (`ResidFAR > 0`, `ZoneDist1 ≠ 'PARK'`).

| Category | Rule (PLUTO `BldgClass`) |
|---|---|
| Vacant | `V0, V1, V2, V3, V9` (V4–V8 are police/fire, school, library/hospital/museum, Port Authority, state/federal sites; exclude them) |
| Surface parking | `G6` (licensed lot), `G7` (unlicensed lot), `Z2` (public parking area), `RP` (condo outdoor parking) |
| Parking garage | `G1`, shown separately from surface parking. Exclude `G0` (small residential garages) and `RG` (condo indoor parking) |
| Warehouse / storage | `E1, E2, E3, E4, E7, E9` with `NumFloors ≤ 2` and `pct_built_std < 25%` |
| Low-rise retail & auto | `K1` (one-story retail), `K5` (stand-alone food), `K6` (shopping center), `K8` (big box with parking), `G2` (auto repair), `G3–G5` (gas stations), `G8`/`GU` (car sales), `GW` (car wash), each with `pct_built_std < 25%` |

Community gardens are already out: PLUTO reclassifies GreenThumb gardens on vacant lots to `QG` (land use 09), and vacant lots zoned PARK to `Q0`.

**Exclude:** NYCHA; `LotType` 8 (alley lot, too narrow to build) and 9 (submerged); lots under 2,000 sq ft; lots with an active new-building job in the Housing Database or recent DOB NOW filings (avoid double-counting). Active means Housing Database `Job_Type = New Building` with status 1–4, or a recent DOB NOW `New Building` / `ALT-CO - New Building…` job in the recent-filings layer, on the same BBL. Also lots in a combined site (§3, D24) that has already built 75% or more of its allowed floor area: the room has been used next door.

**Unknown floor area:** the warehouse and low-rise retail/auto rules need `pct_built_std`, so lots whose `BldgArea` is unknown (`BldgArea = 0 AND NumBldgs > 0`, or `AreaSource = '0'`) can't qualify for those two categories. Vacant, parking and garage lots don't depend on floor area.

**Map display:** a point map can only show 3 colors that stay distinguishable for color-blind readers, so the map folds the five categories into three groups: vacant; parking (surface lots + garages); low-rise warehouse, retail & auto. Tables keep all five.

**Flag:** landmarks, historic districts, (E) designations (`EDesigNum` not null: environmental cleanup or noise requirements), city-owned (`OwnerType = 'C'`; interesting in its own right as public land).

**Neighborhood metrics:** count and acreage by category; unused floor area on underused lots (`allowed_std_area − built_area`).

**Separate bucket (optional):** the same lot types in districts where housing isn't allowed (`ResidFAR = 0`, mostly M districts) → "would need a rezoning."

**Caveat in UI:** building classes lag reality. A lot may already be under construction or used differently than DOF records show. Note that DOF reverts a new building to a vacant class if it isn't finished by April 14 of the assessment year, so some "vacant" lots are active construction sites (the pipeline exclusion catches most of these).

## 5. Address lookup
1. **Geocode** (D21): NYC Geoclient v2 `search.json` through the `/api/geocode` function. Use `condominiumBillingBbl` when it isn't all zeros (condo unit lots → the billing lot PLUTO uses), else `bbl`. Drop results without a house number (bridges, malls) or with lot ≥ 9000. One result, or an `EXACT_MATCH` first result → go straight to the lot; otherwise show up to 6 "did you mean" choices. A 10-digit BBL also works as input. Responses are cached a day at the CDN; addresses are not logged.
2. **Lot summary from PLUTO** (same fields and formulas as §3, from the R2 lot files): zoning district(s), overlays, special district, limited height, transit zone (`TrnstZone`), MIH options, built floor area with PLUTO's split by use (`ResArea` homes, `ComArea` shops, offices and other uses; any remainder over 2% of `BldgArea` shown as "not broken out", since the sub-areas don't always add up — they do within 2% for 84% of lots with a building in 26v3), allowed floor area (standard and affordable), % built (95–110% worded as "about its zoning limit", §3), land use, homes, floors, year built, and flags (landmark, historic district, E-designation, limited height, split zone, public owner, estimated area). If the lot isn't capacity-eligible, say why instead of a %: housing not allowed, NYCHA, unknown size, or an excluded use.
3. **Location:** the PLUTO lot point (`Latitude`/`Longitude` → EPSG:2263), else the geocoder's State Plane x/y.
4. **Nearby** within a radius of ¼, ½ (default) or 1 mile, straight-line distance in EPSG:2263 feet from the lot point:
   - Housing Database jobs with status 1–4 and net units ≠ 0 (same set as §2's project list).
   - Recent DOB NOW filings (§2 recent layer).
   - Underused lots (§4), using each lot's PLUTO point.
   Points without coordinates are left out. Totals are sums of net units of the listed projects.
5. **On this lot:** if the lot itself is on the underused list or has a pipeline/recent job (same BBL), say so.
6. Show the zoning disclaimer ("an estimate, not a zoning determination or legal advice") and a link to ZoLa.

## 6. Zoning changes
Explains where §3's allowed floor area may be out of date or about to change. No floor area or home counts are estimated for rezonings.

**Rezonings (ZAP).** Zoning Application Portal projects (`hgx4-8ukb`) whose `actions` include `ZM` (zoning map amendment), with their lots from `2iga-a6mk` (`bbl`, 10 characters; rows without one are dropped).
- **Approved:** `approval_date` set, `project_status` not Withdrawn/Terminated, and approved on or after 2021-01-01.
- **In public review:** no approval date, status Active or On-Hold, `public_status = 'In Public Review'` (date shown: `certified_referred`).
- **Filed:** same, with `public_status` Filed or Noticed (date shown: `app_filed_date`).
- Everything else (withdrawn, terminated, older approvals) is left out.
- **Not yet in our numbers:** approved after PLUTO's zoning source date (`RELEASES.pluto.source_dates.zoning`).
- Neighborhood: each lot's PLUTO NTA; a project is listed in every NTA it has lots in, with that NTA's lot count. Lots not in PLUTO are dropped (logged).
- Lot page: "part of the … rezoning" when the lot's BBL is listed; the address page lists rezonings with a lot within the radius (distance to the nearest listed lot).
- Also flagged: City neighborhood plans (`applicant_type = 'DCP'`) and Mandatory Inclusionary Housing (`mih_flag`).
- Not shown: text amendments (e.g. City of Yes) and special permits.

**Affordable Housing Fast Track.** The 12 community districts DCP named on 2026-10-01 (Charter, as amended Nov 2025) as having the lowest affordable housing production: Brooklyn 10, 12, 18; Manhattan 7, 8; Queens 4, 5, 10, 11, 13; Staten Island 2, 3. From 2027-01-01 for five years, rezonings that add affordable housing there get a shorter public review and the City Council no longer has the final say. It is labeled, not modeled: allowed floor area changes only when a rezoning is approved.
- Neighborhood: NTAs whose `cdta2020` is one of the 12 (NTAs nest in CDTAs, which approximate community districts): 58 NTAs, 41 residential.
- Lot page: same test on the lot's NTA.

**Affordable homes and the affordable limit (§3).** On the lot page, a lot above 110% of the standard limit but within 110% of `AffResFAR` is said to use the affordable-housing limit only if a completed Housing Database new building on the lot has `HPDAffrdbl > 0` (HPD-counted affordable homes); the page then gives % built against the affordable limit. Otherwise it says a bonus is possible but unconfirmed. Neighborhood figures don't change.

## Required acknowledgements (must appear in the UI)
1. **Floor area isn't homes.** Capacity is floor area; actual units depend on unit sizes, building design, and other zoning rules.
2. **Coming-soon gaps.** Projects that don't need public review don't appear until they file with DOB. A permit doesn't mean construction has started, and some permitted projects stall.
3. **Recent filings are unverified.** DOB NOW data is applicant-reported and newer than City Planning's last review.
4. **Informal housing isn't counted.** Illegal conversions and unpermitted units (e.g. some basement apartments) aren't in the data.
5. **Address matching can fail.** Some addresses, especially hyphenated Queens addresses and condos, may not match.
6. **Neighborhood boundaries are approximate.** NTAs are a statistical geography and may not match how residents define their neighborhood.
7. **Not legal advice.** Zoning figures are estimates, not a zoning determination. Check ZoLa or a professional before acting.
8. **Data dates.** Each layer shows its source and when it was last updated.
