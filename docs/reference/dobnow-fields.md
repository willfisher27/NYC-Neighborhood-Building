# DOB NOW: Build – Job Application Filings: Fields We Use

Summarized from DOB's data dictionary (xlsx, revision 1.1, 2025-08-06). Keep the original xlsx next to this file. Open Data ID: `w9ak-ipjd`. Updated daily.

⚠️ **The dictionary is incomplete.** ✅ Checked against the API on 2026-12-08: the dataset also has `job_type`, `bbl`, `latitude`, `longitude`, `nta` (2020 NTA **names**), `approved_date`, `signoff_date`, `job_description`, `owner_type`, `filing_review_type`. API column names are snake_case versions of the names below (e.g. `job_filing_number`, `proposed_dwelling_units`).

## One row = one filing
`Job Filing Number` format: `B00123456-I1`
- 1st character: borough letter (`B` Brooklyn, `M` Manhattan, `Q` Queens, `S` Staten Island, `X` Bronx). **Not the 1–5 digit borough code used elsewhere.**
- Next 8 digits: the job's unique number.
- Suffix: `-I1` initial filing (always exactly one), `-P#` post-approval amendment (changes after approval), `-S#` subsequent filing.
- ✅ Observed 2026-12-08: more suffixes exist than the dictionary lists: `-A#`, `-B#`, `-C#`, `-D#`, `-Y#`, `-Z#` (plus a few like `-AR01`). One busy job had `-S`, `-P`, `-Y` and `-Z` filings with different statuses at once.
- **Base job = first 9 characters** (e.g. `B00123456`). One row per job: stage from `-I1`, units from the latest approved `-P#` (methodology.md §2). Don't use "latest filing".

## Status (`filing_status`)
✅ Observed values pulled from the API on 2026-12-08. They differ a lot from the dictionary. Mapping to dashboard stages:

| Dashboard stage | Observed `filing_status` values |
|---|---|
| Filed | Pending Plan Examiner Assignment; Incomplete; Pending CPE/ACPE Assignment; Pending QA Assignment; Pending Prof Cert QA Assignment; Pending Zoning Plan Examiner Assignment |
| Under review (incl. approved, no permit yet) | Plan Examiner Review; Chief Plan Examiner/ Assistant Chief Plan Examiner Review; Zoning Plan Examiner Review; Objections (and "Objections - …" variants); QA Failed; Prof Cert QA Review; Pending QA Review; Pending L2 Review; Awaiting Energy Approval; Loft Board Review; Loft Board QA Failed; Pending Loft Board Submission; **Approved**; PAA Approved |
| Permitted | Permit Issued; Permit Entire; Permit Entire - BC/DBC Review; Permit Entire - BC/DBC Review Objections; SO Plan Examiner Review; Pending SO PE Assignment (sign-off review: work done or nearly done, no CO yet) |
| Complete (not shown as pipeline) | CO Issued; LOC Issued (letter of completion, used for demolitions); Full Demolition Signed-off; Inspection Complete |
| Hidden | Filing Withdrawn; all "On Hold …" values; OnHold-NoGoodCheck; LL 158-2017-Denied; Work Without Permit CPE/ACPE Review (LL 158/17); Intent to Revoke (and variant); Revoked; Disapproved |
| Not housing | TA / PA Certificate of Operation Issued (temporary/public assembly) |

Any status not in this table → log it in the pipeline run and treat as "Under review" until mapped.

Note the Housing Database lumps "approved but no permit" into status 2. Keep "Approved" inside "Under review" in the UI so the two sources line up.

## Job type (`job_type`) — not in the dictionary
Observed 2026-12-08: `Alteration` (834k rows), `New Building` (60k), `Alteration CO` (54k), `No Work` (18k), `ALT-CO - New Building with Existing Elements to Remain` (17k), `Full Demolition` (8k).
- **Plain `Alteration` unit fields are unreliable.** Examples: a scaffolding filing with 0 → 7,501 units, a kitchen-hood job 60 → 6,060 units, all saying "no change in use, egress or occupancy." These are minor-work jobs with no new CO. **Exclude them.**
- Housing-relevant types: `New Building`, `ALT-CO - New Building with Existing Elements to Remain`, `Alteration CO`, `Full Demolition`.
- `New Building` rows usually have `existing_dwelling_units` = null. Treat null as 0.
- Unit columns are **text** in the API; cast to number.

## Fields
| Field | Notes |
|---|---|
| `Job Filing Number` | See above |
| `Filing Status` | See above |
| `House No`, `Street Name`, `Borough` | Address. Borough is a full name (MANHATTAN, BRONX, …). House numbers may contain dashes (Queens) |
| `Block`, `LOT`, `bbl` | Tax block and lot. The API **does** have a `bbl` column (10-char string). If it's blank, build it as borough code (1–5) + block (5 digits) + lot (4 digits), zero-padded |
| `Bin` / `BIN` | Two BIN columns: one from the DOB database, one geocoded from the address. Prefer the geocoded one; note mismatches |
| `Existing Dwelling Units`, `Proposed Dwelling Units` | Applicant-reported. **Net units = proposed − existing.** Not split into Class A/B like the Housing Database |
| `Existing Stories`, `Proposed No of Stories`, `Existing Height`, `Proposed Height` | Applicant-reported |
| `Building Type` | 1 Family, 2 Family, 3 Family, Other |
| `Total Construction Floor Area` | Sq ft of construction |
| `Initial Cost` | Applicant's cost estimate |
| `Request Legalization` | Yes = legalizing work already done. **Legalized units aren't new construction**; exclude. Null on ~99.96% of rows, so this rarely matters |
| `Little E` | Lot has an (E) designation (environmental requirements) |
| `Filing Date` | Date filed |
| `Approved Date` | Date approved (added 2025-08) |
| `First Permit Date` | First permit issued |
| `Signed Off Date` | Work signed off (added 2025-08) |
| `Current Status Date` | Last change to the filing |
| `Latitude`, `Longitude` | Geocoded from the address |
| `NTA`, `Council District`, `Census Tract`, `Commmunity - Board` | Geocoded. ✅ `nta` holds **2020 NTA names** (e.g. `Midtown-Times Square`), not codes. Map to codes with the 2020 NTA file (`9nt8-h7nd`); fall back to BBL → PLUTO lot |
| Work type flags (`Sprinkler`, `Plumbing`, `Standpipe`, `Antenna`, `Curb Cut`, `Sign`, `Fence`, `Scaffold`, `Shed`) | TRUE/FALSE. Not needed for housing |

Ignore for this project: applicant, owner, and filing representative names/addresses; energy code fields; special/progress inspection fields.
