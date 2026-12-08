"""Metric definitions. Each function implements a section of docs/methodology.md.

All functions take a DuckDB connection and read/write named tables, so the same
SQL runs on the real data (build.py) and on hand-built fixtures (tests/).

Input tables expected:
  lots  - normalized PLUTO lots (see stage.py), one row per BBL, with nta2020
  hdb   - normalized Housing Database jobs (see stage.py)
"""

from __future__ import annotations

import duckdb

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

UNDERUSED_PCT_THRESHOLD = 0.25
MIN_UNDERUSED_LOT_AREA = 2000  # sq ft


def _sql_list(values: tuple[str, ...]) -> str:
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def lot_metrics(con: duckdb.DuckDBPyConnection) -> None:
    """Per-lot capacity (§3) and underused-lot category (§4) -> table lot_metrics."""
    con.execute(
        f"""
        CREATE OR REPLACE TABLE lot_metrics AS
        WITH base AS (
            SELECT
                *,
                regexp_matches(coalesce(ownername, ''), '^NYC\\s+HOUSING AUTHORITY') AS is_nycha,
                -- BldgArea unknown: 0 with buildings present, or AreaSource 0
                ((coalesce(bldgarea, 0) = 0 AND coalesce(numbldgs, 0) > 0)
                    OR coalesce(areasource, '') = '0') AS area_unknown,
                (coalesce(residfar, 0) > 0 AND coalesce(zonedist1, '') <> 'PARK') AS housing_allowed,
                (coalesce(landuse, '') IN ('07', '09')
                    OR coalesce(bldgclass, '') = 'Z8'
                    -- no land-use code and not housing: easements, misc (incl. park land), DRE
                    OR coalesce(bldgclass, '') IN ('Z7', 'Z9', 'Y5')
                    OR coalesce(plutomapid, '') <> '1') AS capacity_excluded_use
            FROM lots
        ),
        area AS (
            SELECT
                *,
                residfar * lotarea AS allowed_std_area,
                (CASE WHEN affresfar IS NULL OR affresfar = 0 OR affresfar < residfar
                      THEN residfar ELSE affresfar END) * lotarea AS allowed_aff_area,
                coalesce(bldgarea, 0) AS built_area,
                CASE WHEN residfar * lotarea > 0
                     THEN coalesce(bldgarea, 0) / (residfar * lotarea) END AS pct_built_std
            FROM base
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
            coalesce(splitzone, '') = 'Y' AS flag_splitzone,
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
            SELECT DISTINCT bbl FROM hdb
            WHERE job_type = 'New Building' AND status_code BETWEEN 1 AND 4
        ) a USING (bbl)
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


def run_all(con: duckdb.DuckDBPyConnection) -> None:
    lot_metrics(con)
    nta_capacity(con)
    nta_underused(con)
    built_by_year(con)
    permits_by_year(con)
    pipeline(con)
