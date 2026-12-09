# PLUTO / MapPLUTO: Fields We Use (version 26v3, November 2026)

Summarized from DCP's PLUTO Data Dictionary (26v3). Keep the original PDF next to this file as the source of truth.

## Release history that matters (from the 26v3 README)
- **Major releases** (quarterly, e.g. 26v3) update all fields. **Minor releases** (monthly, e.g. 26v3.1) update only zoning fields: ZoneDist1–4, Overlay1–2, SPDist1–3, LtdHeight, SplitZone, ResidFAR, CommFAR, FacilFAR, ZoneMap, ZMCode, TaxMap, EDesigNum.
- **25v2:** ResidFAR/CommFAR/FacilFAR updated for City of Yes.
- **25v4:** FAR fields fixed to use only `ZoneDist1`.
- **26v1:** added `AffResFAR`, `ManuFAR`, `TrnstZone`, `MIHOption1–4`.
- **26v3:** new districts M1-4/R6-1 and M14A/R7X.
- 2025 releases added many new mixed manufacturing/residential districts (e.g. `M1-2A/R7A`, `M1-6A/R9`). These allow housing, so their `ResidFAR > 0`. Warehouses in them count as underused lots.
- 26v3 source dates: zoning 2026-09-30; DOF PTS/CAMA 2026-10-26; tax map 2026-10-02; LPC landmarks 2026-06-18; GreenThumb gardens 2026-10-21; building footprints 2026-10-25.

## Dataset basics
- **One row = one tax lot.** Condos are aggregated to one record per **billing lot** (lot numbers 7501–7599); unit lots (1001–6999) aren't separate records.
- **Version field:** `Version`, format `YYv#.#` (e.g. `26v3`).
- **Coordinates:** `Latitude`/`Longitude` in WGS84; `XCoord`/`YCoord` in NY–Long Island State Plane.
- **MapPLUTO** comes in two versions: water areas included, and clipped to the shoreline (use clipped for maps). `PLUTOMapID` says which files a lot appears in.
- **`DCPEdited = 1`** means DCP corrected something; the change file `PLUTOChangeFileYYv#.#.csv` lists which fields.

## Identity & location
| Field | Notes |
|---|---|
| `BBL` | 10 digits: borough (1) + block (5, zero-padded) + lot (4, zero-padded). Condos use the billing lot. **Store as a string** |
| `BoroCode` | 1 Manhattan, 2 Bronx, 3 Brooklyn, 4 Queens, 5 Staten Island |
| `Address` | Low number of the address range; vacant lots and parks may have only a street name. Most Queens house numbers contain a hyphen |
| `CD`, `Council`, `BCT2020`, `BCTCB2020` | Boundaries. **No NTA field**: assign NTAs by spatial join (lot centroid) or via 2020 census tract/block |

## Zoning
| Field | Notes |
|---|---|
| `ZoneDist1` | District covering the largest share of the lot. Lots touching mapped parks/playgrounds/public space get `PARK` |
| `ZoneDist2–4` | Other districts covering ≥10% of the lot |
| `Overlay1–2` | Commercial overlays (C1/C2) |
| `SPDist1–3` | Special purpose districts covering ≥10% of the lot (codes in dictionary Appendix A) |
| `LtdHeight` | Limited height districts (LH-1, LH-1A) |
| `SplitZone` | `Y` if the lot has a second zoning district, overlay, or special district. ✅ Open Data (2026-12-08) sends `true`/`false` instead (19,953 lots `true`). |
| `ResidFAR` | **Max residential FAR for standard residences**, based on `ZoneDist1` only. Excludes plaza/arcade bonuses. For R6, R7-1, R7-2, R8, R9 it's the max under ideal conditions (sky exposure plane buildings), so an upper bound. ZR §23-20 |
| `AffResFAR` | **Max residential FAR for affordable housing** (the City of Yes UAP figure), based on `ZoneDist1`; **if `ZoneDist1` doesn't allow residential, falls back to `ZoneDist2`→`3`→`4`** (README). ZR §23-20. Added in 26v1. Not updated in monthly minor releases |
| `CommFAR`, `FacilFAR`, `ManuFAR` | Max commercial / community facility / manufacturing FAR |
| `TrnstZone` | Transit zone: Manhattan Core, LIC Parking Area, Inner Transit Zone, Outer Transit Zone, Beyond the Greater Transit Zone |
| `MIHOption1–4` | `1` if that Mandatory Inclusionary Housing option applies. ✅ Open Data (`64uk-42ks`, 2026-12-08) sends `true` or empty instead. |
| `EDesigNum` | (E) designation: environmental requirements (hazmat, noise, air) |

## Land use & building class
| Field | Notes |
|---|---|
| `LandUse` | DCP's 11 categories, derived from `BldgClass` (see table below) |
| `BldgClass` | DOF building class (Appendix C). DCP adds: `Q0` = vacant lot zoned PARK; `QG` = vacant lot with a GreenThumb community garden (moved to land use 09); condo mixed-use classes RC, RD, RI, RM, RX, RZ |
| `OwnerType` | `C` city, `M` mixed city/private, `O` public authority/state/federal, `P` private, `X` fully tax-exempt, blank = unknown (usually private). Check `OwnerName` for specifics |
| `OwnerName` | Public owner names are normalized (e.g. NYC DEPARTMENT OF PARKS AND RECREATION) |
| `HistDist`, `Landmark` | Historic district name; individual/interior landmark status |

**Land use categories (Appendix D):**
| Code | Category | Building classes |
|---|---|---|
| 01 | One & two family | A*, B*, Z0 |
| 02 | Multi-family walk-up | C0–C6, C8, C9, CM, R1, R2, R3, R6 |
| 03 | Multi-family elevator | D0–D5, D8, D9, H6, H7, R4, RD |
| 04 | Mixed residential & commercial | C7, D6, D7, K4, O8, R8, R9, RM, RR, RX, RZ, S* |
| 05 | Commercial & office | G8, GU, GW, H1–H5, H9, HB, HH, HR, HS, J*, K1–K3, K5–K9, O1–O7, O9, P1, R5, R7, RB, RC, RH, RI, RK, RS |
| 06 | Industrial & manufacturing | E*, F*, L*, RW |
| 07 | Transportation & utility | G2–G5, G9, T*, U*, Y6–Y9 |
| 08 | Public facilities & institutions | H8, I*, M*, N*, P2, P3, P5, P7–P9, RA, W*, Y1–Y4, Z1, Z3–Z5 |
| 09 | Open space & recreation | P4, P6, Q*, Z8 |
| 10 | Parking | G0, G1, G6, G7, RG, RP, Z2 |
| 11 | Vacant land | V* |
Not assigned: R0, Y5, Z7, Z9.

**Building classes that matter for underused lots:**
- Vacant: V0 zoned residential (not Manhattan), V1 zoned commercial or Manhattan residential, V2 commercial next to 1–2 family homes, V3 primarily residential, V9 miscellaneous. **Government/institutional vacant:** V4 police/fire, V5 school site/yard, V6 library/hospital/museum, V7 Port Authority, V8 state/federal.
- Parking: G0 residential (tax class 1) garage, G1 parking garage, G6 licensed parking lot, G7 unlicensed parking lot, RG condo indoor parking, RP condo outdoor parking, Z2 public parking area.
- Warehouses: E1, E2 (contractor's), E3, E4, E7 (self storage), E9.
- Retail: K1 one-story retail, K5 stand-alone food, K6 shopping center, K8 big box with parking.
- Auto uses: G2 auto body/repair, G3–G5 gas stations, G8/GU car sales, GW car wash.

## Size & built area
| Field | Notes |
|---|---|
| `LotArea` | Sq ft. **Includes beds of mapped-but-unbuilt "paper streets"** |
| `BldgArea` | Gross sq ft of all buildings (condos: net, from the condo declaration). A rough estimate, not zoning floor area per ZR §12-10. `0` with `NumBldgs > 0` = **not available**; `0` with `NumBldgs = 0` = no building |
| `AreaSource` | How `BldgArea` was set: `0` not available, `2` DOF PTS, `4` vacant (V*, no buildings, area 0), `5` estimated from dimensions × floors for the **primary building only**, `7` DOF CAMA (excludes below-grade finished basements) |
| `ResArea`, `ComArea`, etc. | Floor area by use. Sub-areas don't always sum to `BldgArea` |
| `BuiltFAR` | `BldgArea / LotArea`, DCP's estimate |
| `NumBldgs`, `NumFloors` | Building count; floors of the tallest building |
| `UnitsRes` | Residential units (excludes hotels, nursing homes, SROs; includes super's basement unit) |
| `LotFront`, `LotDepth`, `IrrLotCode`, `LotType` | `LotType 8` alley lot (too narrow to build on, usually ≤12 ft wide); `9` submerged |
| `YearBuilt` | Accurate to the decade, not the year |
