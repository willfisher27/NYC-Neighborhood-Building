# DCP Housing Database: Project-Level Fields (release 26q2.1)

Summarized from DCP's Housing Database data dictionary (xlsx, revision 9/2026). Keep the original xlsx next to this file as the source of truth.

## Dataset basics
- **One row = one DOB job** (new building, major alteration, or demolition) that affects Class A, Class B, or hotel units. Only jobs flagged `ResidFlag = residential` are included.
- **Two versions:** `HousingDB_post2010` (active + completed; what we use) and `HousingDB_post2010_inactive_included` (adds withdrawn, stalled, duplicate jobs).
- **Published:** every 6 months (Q2 and Q4 releases). The underlying DOB data changes daily.
- **Geometry:** Latitude/Longitude in WGS84 (EPSG:4326). Shapefile/GDB versions use NY State Plane Long Island, feet (EPSG:2263).
- **Version field:** current value `26q2.1`. The 26q2.1 release added `HPDAffrdbl`, `HPD_id`, `HPD_jobrel` and dropped some fields from the public file.
- **Built from:** DOB BIS job filings, permit issuance, and CO open data tables, plus manual DCP research. Fields come from `dob_jobapplications`, `dob_permitissuance`, `dob_cofos`.

## Fields we use

### Identity & type
| Field | Meaning / notes |
|---|---|
| `Job_Number` | DOB job number. Unique ID. 9 digits, first digit = borough (BIS format) |
| `Job_Type` | `New Building`, `Alteration` (A1 only), `Demolition` (includes partial demolitions and garages) |
| `Job_Status` | `1. Filed`, `2. Plan Examination`, `3. Permitted`, `4. Partial Complete`, `5. Complete`, `9. Withdrawn`. See methodology.md §2 |
| `ResidFlag` / `NonresidFlag` | Residential / non-residential involvement. Both can be set; doesn't prove mixed use |

### Units
| Field | Meaning / notes |
|---|---|
| `ClassAInit` | Class A units before the job (applicant-reported, DCP-edited). 0 for new buildings |
| `ClassAProp` | Class A units proposed after the job. 0 for demolitions |
| `ClassANet` | `ClassAProp − ClassAInit`. **Our main unit measure** |
| `HotelInit` / `Hotel_Prop` | Hotel units (Class B subtype), from DCP manual research only |
| `OtherBInit` / `OtherBProp` | Other Class B units (SROs, dorms, shelters, some supportive housing), manual research only |
| `Units_CO` | Dwelling units on the latest temporary/final CO. **May include Class B and hotel units** |
| `HPDAffrdbl` | Affordable units associated with the project (HPD). New in 26q2.1 |

### Dates & years
| Field | Meaning / notes |
|---|---|
| `DateFiled` | Status A (pre-filing). Job number assigned |
| `DatePermit` | Status Q (first permit). Construction may begin. Use for permits-per-year |
| `PermitYear` | Year of `DatePermit` |
| `DateComplt` | NB/Alteration: earliest CO date. Demolition: status Q date (only if the job reached status X). Blank = no CO yet |
| `CompltYear` | Year of `DateComplt`. **Use this for "built over time"** |
| `DateLstUpd` | Last DOB action on the job |

### Location
| Field | Meaning / notes |
|---|---|
| `BBL`, `BIN` | Tax lot and building IDs. Join to PLUTO on BBL |
| `Boro` | 1 Manhattan, 2 Bronx, 3 Brooklyn, 4 Queens, 5 Staten Island |
| `AddressNum`, `AddressSt` | From Geosupport, falling back to the DOB filing |
| `NTA2020`, `NTAName20` | **2020 NTA code and name, already assigned.** No spatial join needed |
| `CDTA2020`, `ComunityDist`, `CouncilDist`, `BCT2020`, `BCTCB2020` | Other boundaries (note DCP's spelling `ComunityDist`) |
| `Latitude`, `Longitude`, `GeomSource` | Point location and where it came from (building footprint centroid, Geosupport, PLUTO lot centroid, or DOB lat/lon) |

### Context (applicant-reported, use with care)
| Field | Meaning / notes |
|---|---|
| `ZoningDist1–3`, `SpecialDist1–2` | Zoning per the applicant at filing. Inconsistent. **Use PLUTO for zoning, not these** |
| `Landmark` | Landmark flag from the DOB filing |
| `FloorsInit`, `FloorsProp`, `Enlargemnt` | Stories before/after; horizontal/vertical enlargement |
| `Occ_Init`, `Occ_Prop` | Existing/proposed occupancy (one code per job, even in mixed-use buildings) |
| `Bldg_Class` | DOF building class |
| `Ownership` | Public/private/nonprofit recode |
| `HPD_id`, `HPD_jobrel` | Link to HPD projects; relationship can be 1:1, 1:many, many:1, many:many |
| `PL_FIRM07`, `PL_PFIRM15` | Lot partly in the 2007 / 2015 preliminary 1% floodplain |
| `DCPEdited` | Fields DCP manually overwrote |

## Not in the public file
- No completed-units percentage. `classa_complt_pct` is used internally to assign "4. Partial Complete" but isn't published.
- Summary files (not the project-level file) get a new `CompYYYY` column each Q2 release.
