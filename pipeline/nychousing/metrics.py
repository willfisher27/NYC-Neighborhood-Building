"""Metric definitions. Each function implements a section of docs/methodology.md.

All functions take a DuckDB connection and read/write named tables, so the same
SQL runs on the real data (build.py) and on hand-built fixtures (tests/).

Input tables expected:
  lots  - normalized PLUTO lots (see stage.py), one row per BBL, with nta2020
  hdb   - normalized Housing Database jobs (see stage.py)
"""

from __future__ import annotations

import duckdb

from .combined_lots import SITE_USED_THRESHOLD, combined_sites  # noqa: F401 (re-exported)
from .streets import QH_FAR, wide_street_eligible

# methodology.md §4 building-class lists
VACANT = ("V0", "V1", "V2", "V3", "V9")
SURFACE_PARKING = ("G6", "G7", "Z2", "RP")
GARAGE = ("G1",)
WAREHOUSE = ("E1", "E2", "E3", "E4", "E7", "E9")
LOWRISE_RETAIL_AUTO = ("K1", "K5", "K6", "K8", "G2", "G3", "G4", "G5", "G8", "GU", "GW")

UNDERUSED_CATEGORIES = {
    "vacant": "Vacant land",
    "surface_parking": "Surface parking",
    "parking_garage": "Parking garage",
    "warehouse": "Low-rise warehouse / storage",
    "lowrise_retail_auto": "Low-rise retail & auto",
}

# Housing Database job_status leading digit -> pipeline stage (methodology.md §2)
STAGES = {
    1: ("filed", "Filed"),
    2: ("under_review", "Under review"),
    3: ("permitted", "Permitted"),
    4: ("partly_finished", "Partly finished"),
    5: ("built", "Built"),
}

# DOB NOW filing_status -> stage (observed values, dobnow-fields.md). The job's stage
# comes from its initial (-I1) filing. Unlisted statuses count as under_review and are logged.
DOBNOW_STAGE = {
    "filed": [
        "Pending Plan Examiner Assignment", "Incomplete", "Pending CPE/ACPE Assignment",
        "Pending QA Assignment", "Pending Prof Cert QA Assignment",
        "Pending Zoning Plan Examiner Assignment",
    ],
    "under_review": [
        "Plan Examiner Review", "Chief Plan Examiner/ Assistant Chief Plan Examiner Review",
        "Zoning Plan Examiner Review", "Objections", "Objections and Referred to Energy",
        "Objections - Update Energy", "QA Failed", "Prof Cert QA Review", "Pending QA Review",
        "Pending L2 Review", "Awaiting Energy Approval", "Loft Board Review", "Loft Board QA Failed",
        "Pending Loft Board Submission", "Approved", "PAA Approved",
    ],
    "permitted": [
        "Permit Issued", "Permit Entire", "Permit Entire - BC/DBC Review",
        "Permit Entire - BC/DBC Review Objections", "SO Plan Examiner Review", "Pending SO PE Assignment",
    ],
    "complete": ["CO Issued", "LOC Issued", "Full Demolition Signed-off", "Inspection Complete"],
    "not_housing": ["TA Certificate of Operation Issued", "PA Certificate of Operation Issued"],
    "hidden": [
        "Filing Withdrawn", "OnHold-NoGoodCheck", "LL 158-2017-Denied",
        "Work Without Permit CPE/ACPE Review (LL 158/17)", "Intent to Revoke",
        "Intent to Revoke - Audit Review in Progress", "Revoked", "Disapproved",
    ],
}
RECENT_STAGES = {"filed": "Filed", "under_review": "Under review", "permitted": "Permitted"}
# post-approval amendments (-P#) whose unit counts we trust
APPROVED_AMENDMENT = ("Approved", "PAA Approved", "Permit Issued", "Permit Entire", "CO Issued", "LOC Issued")

UNDERUSED_PCT_THRESHOLD = 0.25
MIN_UNDERUSED_LOT_AREA = 2000  # sq ft


def _sql_list(values: tuple[str, ...]) -> str:
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def recent_filings(con: duckdb.DuckDBPyConnection, cutoff: str) -> list[str]:
    """§2 recent filings layer (DOB NOW) -> table recent. Returns unmapped statuses.

    One row per job (base number = first 9 characters):
      - only jobs whose initial filing (-I1) is after the Housing Database cutoff
      - stage from the -I1 filing's status (later -S/-Z/-Y filings are separate work types)
      - units from the latest approved post-approval amendment (-P#), else from -I1
      - drop: legalizations, hidden/complete statuses, net 0, jobs already in the Housing Database
      - NTA from the 2020 NTA name, else from the PLUTO lot
    """
    con.execute("CREATE OR REPLACE TEMP TABLE dob_stage_map (status VARCHAR, stage VARCHAR)")
    con.executemany(
        "INSERT INTO dob_stage_map VALUES (?, ?)",
        [(st, stage) for stage, sts in DOBNOW_STAGE.items() for st in sts],
    )
    con.execute(
        f"""
        CREATE OR REPLACE TABLE recent AS
        WITH i1 AS (
            SELECT * FROM dobnow
            WHERE filing_kind = 'I' AND filing_seq = 1 AND filing_date > DATE '{cutoff}'
        ),
        amend AS (
            SELECT base_job, arg_max(proposed_units, filing_seq) AS proposed_units,
                   arg_max(existing_units, filing_seq) AS existing_units,
                   bool_or(coalesce(request_legalization, '') = 'Yes') AS legalization
            FROM dobnow
            WHERE filing_kind = 'P' AND filing_status IN {_sql_list(APPROVED_AMENDMENT)}
                  AND proposed_units IS NOT NULL
            GROUP BY base_job
        ),
        jobs AS (
            SELECT
                i.base_job AS job, i.job_type AS type, i.filing_status AS status,
                CASE WHEN i.filing_status ILIKE 'on%hold%' THEN 'hidden'
                     ELSE coalesce(m.stage, 'under_review') END AS stage,
                m.stage IS NULL AND NOT i.filing_status ILIKE 'on%hold%' AS unmapped,
                i.address, i.bbl, i.filing_date AS filed, i.first_permit_date AS permitted, i.floors,
                coalesce(a.proposed_units, i.proposed_units, 0) - coalesce(a.existing_units, i.existing_units, 0) AS units,
                coalesce(i.request_legalization, '') = 'Yes' OR coalesce(a.legalization, false) AS legalization,
                i.latitude, i.longitude, i.nta_name
            FROM i1 i
            LEFT JOIN amend a USING (base_job)
            LEFT JOIN dob_stage_map m ON m.status = i.filing_status
        )
        SELECT j.* EXCLUDE (nta_name), coalesce(n.nta2020, l.nta2020) AS nta2020
        FROM jobs j
        LEFT JOIN nta n ON n.ntaname = j.nta_name
        LEFT JOIN lots l ON l.bbl = j.bbl
        WHERE j.stage IN ('filed', 'under_review', 'permitted')
          AND NOT j.legalization
          AND j.units <> 0
          AND j.job NOT IN (SELECT job_number FROM hdb WHERE job_number IS NOT NULL)
        """
    )
    return [r[0] for r in con.execute("SELECT DISTINCT status FROM recent WHERE unmapped").fetchall()]


def _qh_far() -> str:
    """SQL: Quality Housing FAR blended by the share of the lot within 100 ft of a wide street."""
    cases = " ".join(
        f"WHEN round(residfar, 2) = {k} THEN wide_frac * {wide} + (1 - wide_frac) * {narrow}"
        for k, (narrow, wide) in QH_FAR.items()
    )
    return f"CASE {cases} ELSE residfar END"


def lot_metrics(con: duckdb.DuckDBPyConnection) -> None:
    """Per-lot capacity (§3) and underused-lot category (§4) -> table lot_metrics."""
    con.execute(
        f"""
        CREATE OR REPLACE TABLE lot_metrics AS
        WITH base AS (
            SELECT
                lots.*,
                regexp_matches(coalesce(ownername, ''), '^NYC\\s+HOUSING AUTHORITY') AS is_nycha,
                -- BldgArea unknown: 0 with buildings present, or AreaSource 0
                ((coalesce(bldgarea, 0) = 0 AND coalesce(numbldgs, 0) > 0)
                    OR coalesce(areasource, '') = '0') AS area_unknown,
                (coalesce(residfar, 0) > 0 AND coalesce(zonedist1, '') <> 'PARK') AS housing_allowed,
                -- §3 wide-street adjustment (D22): Quality Housing maximum by street, if higher
                coalesce({wide_street_eligible()}, false) AS wide_rule,
                coalesce(w.wide_frac, 0) AS wide_frac,
                (coalesce(landuse, '') IN ('07', '09')
                    OR coalesce(bldgclass, '') = 'Z8'
                    -- no land-use code and not housing: easements, misc (incl. park land), DRE
                    OR coalesce(bldgclass, '') IN ('Z7', 'Z9', 'Y5')
                    OR coalesce(plutomapid, '') <> '1') AS capacity_excluded_use
            FROM lots
            LEFT JOIN lot_wide w USING (bbl)
        ),
        far AS (
            SELECT
                *,
                CASE WHEN wide_rule THEN greatest(residfar, {_qh_far()}) ELSE residfar END AS std_far
            FROM base
        ),
        area AS (
            SELECT
                *,
                std_far * lotarea AS allowed_std_area,
                (CASE WHEN affresfar IS NULL OR affresfar = 0 OR affresfar < std_far
                      THEN std_far ELSE affresfar END) * lotarea AS allowed_aff_area,
                coalesce(bldgarea, 0) AS built_area,
                CASE WHEN std_far * lotarea > 0
                     THEN coalesce(bldgarea, 0) / (std_far * lotarea) END AS pct_built_std
            FROM far
        )
        SELECT
            *,
            (housing_allowed AND coalesce(lotarea, 0) > 0 AND NOT area_unknown
                AND NOT capacity_excluded_use AND NOT is_nycha) AS capacity_eligible,
            -- §3 split lots: housing allowed on only part of the lot
            (coalesce(residfar, 0) = 0 AND coalesce(affresfar, 0) > 0
                AND coalesce(zonedist1, '') <> 'PARK' AND coalesce(lotarea, 0) > 0
                AND NOT capacity_excluded_use AND NOT is_nycha) AS partly_residential,
            CASE
                WHEN NOT housing_allowed THEN NULL
                WHEN is_nycha OR coalesce(lottype, '') IN ('8', '9')
                     OR coalesce(lotarea, 0) < {MIN_UNDERUSED_LOT_AREA} THEN NULL
                WHEN bldgclass IN {_sql_list(VACANT)} THEN 'vacant'
                WHEN bldgclass IN {_sql_list(SURFACE_PARKING)} THEN 'surface_parking'
                WHEN bldgclass IN {_sql_list(GARAGE)} THEN 'parking_garage'
                WHEN bldgclass IN {_sql_list(WAREHOUSE)}
                     AND coalesce(numfloors, 0) <= 2
                     AND NOT area_unknown AND pct_built_std < {UNDERUSED_PCT_THRESHOLD}
                     THEN 'warehouse'
                WHEN bldgclass IN {_sql_list(LOWRISE_RETAIL_AUTO)}
                     AND NOT area_unknown AND pct_built_std < {UNDERUSED_PCT_THRESHOLD}
                     THEN 'lowrise_retail_auto'
            END AS underused_candidate,
            -- flags (shown, not excluded)
            landmark IS NOT NULL AS flag_landmark,
            histdist IS NOT NULL AS flag_histdist,
            ltdheight IS NOT NULL AS flag_ltdheight,
            coalesce(lower(splitzone), '') IN ('y', 'true') AS flag_splitzone,  -- Open Data: 'true'/'false'
            coalesce(areasource, '') = '5' AS flag_area_estimated,
            edesignum IS NOT NULL AS flag_edesig,
            coalesce(ownertype, '') = 'C' AS flag_city_owned
        FROM area
        """
    )
    # §4: drop underused candidates that already have an active new-building job.
    con.execute(
        """
        CREATE OR REPLACE TABLE lot_metrics AS
        SELECT
            m.*,
            (m.underused_candidate IS NOT NULL AND a.bbl IS NOT NULL) AS has_active_nb,
            CASE WHEN a.bbl IS NULL THEN m.underused_candidate END AS underused_category
        FROM lot_metrics m
        LEFT JOIN (
            SELECT bbl FROM hdb
            WHERE job_type = 'New Building' AND status_code BETWEEN 1 AND 4
            UNION
            SELECT bbl FROM recent
            WHERE type IN ('New Building', 'ALT-CO - New Building with Existing Elements to Remain')
        ) a USING (bbl)
        """
    )


def nta_recent(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        CREATE OR REPLACE TABLE nta_recent AS
        SELECT nta2020, stage, sum(units) AS net, count(*) AS jobs
        FROM recent WHERE nta2020 IS NOT NULL GROUP BY ALL
        """
    )


def nta_capacity(con: duckdb.DuckDBPyConnection) -> None:
    """§3 neighborhood capacity, floor-area-weighted -> table nta_capacity."""
    con.execute(
        """
        CREATE OR REPLACE TABLE nta_capacity AS
        SELECT
            nta2020,
            count(*) FILTER (WHERE capacity_eligible) AS eligible_lots,
            sum(built_area) FILTER (WHERE capacity_eligible) AS built_area,
            sum(allowed_std_area) FILTER (WHERE capacity_eligible) AS allowed_std_area,
            sum(allowed_aff_area) FILTER (WHERE capacity_eligible) AS allowed_aff_area,
            sum(built_area) FILTER (WHERE capacity_eligible)
                / nullif(sum(allowed_std_area) FILTER (WHERE capacity_eligible), 0) AS pct_built_std,
            sum(built_area) FILTER (WHERE capacity_eligible)
                / nullif(sum(allowed_aff_area) FILTER (WHERE capacity_eligible), 0) AS pct_built_aff,
            sum(allowed_aff_area) FILTER (WHERE capacity_eligible)
                / nullif(sum(allowed_std_area) FILTER (WHERE capacity_eligible), 0) - 1 AS extra_aff_pct,
            count(*) FILTER (WHERE partly_residential) AS partly_residential_lots,
            count(*) FILTER (WHERE capacity_eligible AND flag_landmark) AS flag_landmark,
            count(*) FILTER (WHERE capacity_eligible AND flag_histdist) AS flag_histdist,
            count(*) FILTER (WHERE capacity_eligible AND flag_ltdheight) AS flag_ltdheight,
            count(*) FILTER (WHERE capacity_eligible AND flag_splitzone) AS flag_splitzone,
            count(*) FILTER (WHERE capacity_eligible AND flag_area_estimated) AS flag_area_estimated
        FROM lot_metrics
        WHERE nta2020 IS NOT NULL
        GROUP BY nta2020
        """
    )


def nta_underused(con: duckdb.DuckDBPyConnection) -> None:
    """§4 neighborhood underused-lot summary -> table nta_underused."""
    con.execute(
        """
        CREATE OR REPLACE TABLE nta_underused AS
        SELECT
            nta2020,
            underused_category AS category,
            count(*) AS lots,
            sum(lotarea) / 43560.0 AS acres,
            sum(greatest(allowed_std_area - built_area, 0)) AS unused_area
        FROM lot_metrics
        WHERE underused_category IS NOT NULL AND nta2020 IS NOT NULL
        GROUP BY ALL
        """
    )


def built_by_year(con: duckdb.DuckDBPyConnection) -> None:
    """§1 net Class A units completed per year, split by job type -> table nta_built."""
    con.execute(
        """
        CREATE OR REPLACE TABLE nta_built AS
        SELECT
            nta2020,
            compltyear AS year,
            sum(classanet) FILTER (WHERE job_type = 'New Building') AS new_building,
            sum(classanet) FILTER (WHERE job_type = 'Alteration') AS alteration,
            sum(classanet) FILTER (WHERE job_type = 'Demolition') AS demolition,
            sum(classanet) AS net
        FROM hdb
        WHERE status_code = 5 AND compltyear >= 2010
        GROUP BY ALL
        """
    )


def permits_by_year(con: duckdb.DuckDBPyConnection) -> None:
    """§2 net Class A units permitted per year (PermitYear, any non-withdrawn status)."""
    con.execute(
        """
        CREATE OR REPLACE TABLE nta_permits AS
        SELECT nta2020, permityear AS year, sum(classanet) AS net, count(*) AS jobs
        FROM hdb
        WHERE status_code IN (3, 4, 5) AND permityear >= 2010
        GROUP BY ALL
        """
    )


def pipeline(con: duckdb.DuckDBPyConnection) -> None:
    """§2 pipeline totals by stage -> table nta_pipeline (statuses 1-4 only)."""
    con.execute(
        """
        CREATE OR REPLACE TABLE nta_pipeline AS
        SELECT nta2020, status_code, sum(classanet) AS net, count(*) AS jobs
        FROM hdb
        WHERE status_code BETWEEN 1 AND 4
        GROUP BY ALL
        """
    )


def run_all(con: duckdb.DuckDBPyConnection, cutoff: str) -> list[str]:
    unmapped = recent_filings(con, cutoff)
    nta_recent(con)
    lot_metrics(con)
    combined_sites(con)  # D24: may clear underused_category, so before nta_underused
    nta_capacity(con)
    nta_underused(con)
    built_by_year(con)
    permits_by_year(con)
    pipeline(con)
    return unmapped
