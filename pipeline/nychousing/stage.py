"""Load raw files into DuckDB and normalize types.

Raw CSVs are read as text and cast here, so quirks are handled in one place:
- PLUTO `bbl` arrives as "3026850001.00000000" -> 10-char zero-padded string.
- PLUTO `landuse` arrives as "4" -> "04".
- Housing Database `job_status` strings differ from the dictionary -> match on the leading digit.
"""

from __future__ import annotations

import json

import duckdb

from .config import MANIFEST, REPO
from .streets import stage_wide_streets
from .zoning_changes import stage_zap
from .combined_lots import stage_acris_zoning


def latest_raw(name: str) -> dict:
    if not MANIFEST.exists():
        raise SystemExit("No data/raw/manifest.json. Run the download step first.")
    entries = [e for e in json.loads(MANIFEST.read_text()) if e["dataset"] == name]
    if not entries:
        raise SystemExit(f"No raw file for '{name}'. Run: python -m nychousing.download {name}")
    return entries[-1]


def connect(path: str = ":memory:") -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(path)
    con.execute("INSTALL spatial")
    con.execute("LOAD spatial")
    con.execute("SET geometry_always_xy = true")
    return con


def _bbl(col: str) -> str:
    # split off any ".0000" Socrata adds, then zero-pad. Never cast to integer.
    return f"nullif(lpad(split_part(trim({col}), '.', 1), 10, '0'), '0000000000')"


def _code(col: str, width: int = 1) -> str:
    return f"lpad(CAST(CAST(TRY_CAST({col} AS DOUBLE) AS INTEGER) AS VARCHAR), {width}, '0')"


def _txt(col: str) -> str:
    return f"nullif(trim({col}), '')"


def _num(col: str) -> str:
    return f"TRY_CAST({col} AS DOUBLE)"


def stage_nta(con: duckdb.DuckDBPyConnection, path: str) -> None:
    con.execute(
        f"""
        CREATE OR REPLACE TABLE nta AS
        SELECT nta2020, ntaname, boroname, ntaabbrev, CAST(ntatype AS VARCHAR) AS ntatype,
               cdta2020, cdtaname, geom
        FROM ST_Read('{path}')
        """
    )


def stage_pluto(con: duckdb.DuckDBPyConnection, path: str) -> None:
    text_cols = [
        "address", "cd", "bct2020", "zonedist1", "zonedist2", "zonedist3", "zonedist4",
        "overlay1", "overlay2", "spdist1", "spdist2", "spdist3", "ltdheight", "splitzone",
        "bldgclass", "ownertype", "ownername", "transitzone", "edesignum", "landmark",
        "histdist", "version",
    ]
    num_cols = [
        "lotarea", "bldgarea", "resarea", "comarea", "numbldgs", "numfloors", "unitsres", "yearbuilt", "builtfar",
        "residfar", "affresfar", "commfar", "facilfar", "latitude", "longitude",
    ]
    code_cols = ["areasource", "lottype", "plutomapid", "borocode"]
    select = [f"{_bbl('bbl')} AS bbl", f"{_code('landuse', 2)} AS landuse"]
    select += [f"{_txt(c)} AS {c}" for c in text_cols]
    select += [f"{_num(c)} AS {c}" for c in num_cols]
    select += [f"{_code(c)} AS {c}" for c in code_cols]
    # Open Data sends these as 'true'/null (the dictionary says 1); accept both
    select += [f"coalesce(lower(CAST(mih_opt{i} AS VARCHAR)) IN ('true', '1', '1.0'), false) AS mih_opt{i}" for i in range(1, 5)]
    con.execute(
        f"""
        CREATE OR REPLACE TABLE pluto AS
        SELECT {', '.join(select)}
        FROM read_csv('{path}', all_varchar = true, header = true)
        """
    )


def assign_lot_nta(con: duckdb.DuckDBPyConnection) -> dict:
    """methodology.md Geography: lot point (lat/lon) in 2020 NTA polygon.

    Fallback for lots with no coordinates or whose point falls outside every NTA
    (shoreline/pier lots): the NTA most lots in the same 2020 census tract got.
    NTAs are built from whole 2020 tracts, so this is exact in practice.
    """
    con.execute(
        """
        CREATE OR REPLACE TABLE lots AS
        WITH pts AS (
            SELECT *,
                   CASE WHEN latitude IS NOT NULL AND longitude IS NOT NULL
                        THEN ST_Point(longitude, latitude) END AS pt
            FROM pluto
        ),
        joined AS (
            SELECT p.* EXCLUDE (pt), n.nta2020 AS nta_spatial,
                   ST_X(ST_Transform(p.pt, 'EPSG:4326', 'EPSG:2263')) AS x_2263,
                   ST_Y(ST_Transform(p.pt, 'EPSG:4326', 'EPSG:2263')) AS y_2263
            FROM pts p
            LEFT JOIN nta n ON ST_Contains(n.geom, p.pt)
        ),
        tract_nta AS (
            SELECT bct2020, arg_max(nta_spatial, n) AS nta_tract
            FROM (SELECT bct2020, nta_spatial, count(*) AS n FROM joined
                  WHERE nta_spatial IS NOT NULL AND bct2020 IS NOT NULL GROUP BY ALL)
            GROUP BY bct2020
        )
        SELECT j.* EXCLUDE (nta_spatial),
               coalesce(j.nta_spatial, t.nta_tract) AS nta2020,
               CASE WHEN j.nta_spatial IS NOT NULL THEN 'spatial'
                    WHEN t.nta_tract IS NOT NULL THEN 'tract' END AS nta_method
        FROM joined j LEFT JOIN tract_nta t USING (bct2020)
        """
    )
    dupes = con.execute("SELECT count(*) - count(DISTINCT bbl) FROM lots").fetchone()[0]
    if dupes:
        raise RuntimeError(f"{dupes} lots matched more than one NTA")
    stats = dict(
        con.execute(
            "SELECT coalesce(nta_method, 'unassigned'), count(*) FROM lots GROUP BY ALL"
        ).fetchall()
    )
    return stats


def stage_housingdb(con: duckdb.DuckDBPyConnection, path: str) -> None:
    con.execute(
        f"""
        CREATE OR REPLACE TABLE hdb AS
        WITH raw AS (SELECT * FROM read_csv('{path}', all_varchar = true, header = true))
        SELECT
            {_txt('job_number')} AS job_number,
            {_txt('job_type')} AS job_type,
            {_txt('job_status')} AS job_status,
            TRY_CAST(left(trim(job_status), 1) AS INTEGER) AS status_code,
            CAST(TRY_CAST(compltyear AS DOUBLE) AS INTEGER) AS compltyear,
            CAST(TRY_CAST(permityear AS DOUBLE) AS INTEGER) AS permityear,
            coalesce({_num('classanet')}, 0) AS classanet,
            {_num('classainit')} AS classainit,
            {_num('classaprop')} AS classaprop,
            {_num('hpdaffrdbl')} AS hpdaffrdbl,
            {_bbl('bbl')} AS bbl,
            {_txt('bin')} AS bin,
            trim(concat_ws(' ', {_txt('addressnum')}, {_txt('addressst')})) AS address,
            CAST(TRY_CAST(datefiled AS TIMESTAMP) AS DATE) AS datefiled,
            CAST(TRY_CAST(datepermit AS TIMESTAMP) AS DATE) AS datepermit,
            CAST(TRY_CAST(datecomplt AS TIMESTAMP) AS DATE) AS datecomplt,
            CAST(TRY_CAST(datelstupd AS TIMESTAMP) AS DATE) AS datelstupd,
            {_num('floorsprop')} AS floorsprop,
            {_txt('nta2020')} AS nta2020,
            {_txt('ntaname20')} AS ntaname20,
            {_num('latitude')} AS latitude,
            {_num('longitude')} AS longitude,
            {_txt('version')} AS version
        FROM raw
        """
    )


def stage_dobnow(con: duckdb.DuckDBPyConnection, path: str) -> None:
    """DOB NOW filings (one row per filing). Unit columns arrive as text."""
    con.execute(
        f"""
        CREATE OR REPLACE TABLE dobnow AS
        WITH raw AS (SELECT * FROM read_csv('{path}', all_varchar = true, header = true))
        SELECT
            trim(job_filing_number) AS job_filing_number,
            left(trim(job_filing_number), 9) AS base_job,
            regexp_extract(trim(job_filing_number), '-([A-Z]+)(\\d+)$', 1) AS filing_kind,
            TRY_CAST(regexp_extract(trim(job_filing_number), '-([A-Z]+)(\\d+)$', 2) AS INTEGER) AS filing_seq,
            {_txt('filing_status')} AS filing_status,
            {_txt('job_type')} AS job_type,
            regexp_replace(trim(concat_ws(' ', {_txt('house_no')}, {_txt('street_name')})), '\\s+', ' ', 'g') AS address,
            {_bbl('bbl')} AS bbl,
            {_num('existing_dwelling_units')} AS existing_units,
            {_num('proposed_dwelling_units')} AS proposed_units,
            {_num('proposed_no_of_stories')} AS floors,
            {_txt('request_legalization')} AS request_legalization,
            CAST(TRY_CAST(filing_date AS TIMESTAMP) AS DATE) AS filing_date,
            TRY_CAST(current_status_date AS TIMESTAMP) AS current_status_date,
            CAST(TRY_CAST(first_permit_date AS TIMESTAMP) AS DATE) AS first_permit_date,
            {_num('latitude')} AS latitude,
            {_num('longitude')} AS longitude,
            {_txt('nta')} AS nta_name
        FROM raw
        """
    )


def stage_census_units(con: duckdb.DuckDBPyConnection, path: str) -> None:
    """2020 Census housing units per NTA, from DCP's Housing Database NTA summary.
    Its NTA columns are mislabeled nta2010/ntaname2010 but hold 2020 codes."""
    con.execute(
        f"""
        CREATE OR REPLACE TABLE census_units AS
        SELECT trim(nta2010) AS nta2020, TRY_CAST(cenunits20 AS DOUBLE) AS homes_2020
        FROM read_csv('{path}', all_varchar = true, header = true)
        """
    )


def stage_all(con: duckdb.DuckDBPyConnection) -> dict:
    files = {n: latest_raw(n) for n in ("nta", "pluto", "housingdb", "housingdb_nta", "dobnow", "streets", "mappluto",
                                        "zap", "zap_bbl", "acris_zoning")}
    stage_nta(con, str(REPO / files["nta"]["file"]))
    stage_pluto(con, str(REPO / files["pluto"]["file"]))
    stage_housingdb(con, str(REPO / files["housingdb"]["file"]))
    stage_census_units(con, str(REPO / files["housingdb_nta"]["file"]))
    stage_dobnow(con, str(REPO / files["dobnow"]["file"]))
    nta_stats = assign_lot_nta(con)
    wide = stage_wide_streets(con, str(REPO / files["streets"]["file"]), str(REPO / files["mappluto"]["file"]))
    stage_zap(con, str(REPO / files["zap"]["file"]), str(REPO / files["zap_bbl"]["file"]))
    acris = stage_acris_zoning(con, str(REPO / files["acris_zoning"]["file"]))
    return {"files": files, "lot_nta_assignment": nta_stats, "wide_streets": wide, "acris_zoning": acris}
