"""Paths, dataset definitions, and release metadata.

Dataset IDs and column names here were checked against the live Open Data API
on 2026-12-08 (see docs/data-sources.md).
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "data" / "raw"
PROCESSED = REPO / "data" / "processed"
WEB_DATA = REPO / "web" / "public" / "data"
MANIFEST = RAW / "manifest.json"

SOCRATA_BASE = "https://data.cityofnewyork.us"

# PLUTO columns we keep. Open Data uses different names than the PDF dictionary
# for a few of them: transitzone (TrnstZone), mih_opt1-4 (MIHOption1-4), mnffar (ManuFAR).
PLUTO_COLUMNS = [
    "bbl", "borocode", "block", "lot", "address", "cd", "bct2020",
    "zonedist1", "zonedist2", "zonedist3", "zonedist4", "overlay1", "overlay2",
    "spdist1", "spdist2", "spdist3", "ltdheight", "splitzone",
    "bldgclass", "landuse", "ownertype", "ownername",
    "lotarea", "bldgarea", "areasource", "numbldgs", "numfloors", "unitsres",
    "lottype", "yearbuilt", "builtfar",
    "residfar", "affresfar", "commfar", "facilfar",
    "transitzone", "mih_opt1", "mih_opt2", "mih_opt3", "mih_opt4",
    "edesignum", "landmark", "histdist", "plutomapid",
    "latitude", "longitude", "version",
]

HOUSINGDB_COLUMNS = [
    "job_number", "job_type", "job_status", "compltyear", "permityear",
    "classainit", "classaprop", "classanet", "units_co",
    "boro", "bin", "bbl", "addressnum", "addressst",
    "datefiled", "datepermit", "datelstupd", "datecomplt",
    "floorsinit", "floorsprop", "nta2020", "ntaname20",
    "latitude", "longitude", "version", "hpdaffrdbl",
]

DATASETS: dict[str, dict] = {
    "housingdb": {
        "id": "br6q-ssj3",
        "title": "DCP Housing Database, project-level (standard version)",
        "format": "csv",
        "select": HOUSINGDB_COLUMNS,
    },
    "housingdb_nta": {
        "id": "kyz5-72x5",
        "title": "DCP Housing Database by 2020 NTA (used for the sanity check)",
        "format": "csv",
        # Columns are mislabeled nta2010/ntaname2010 but hold 2020 codes.
        "select": None,
        "exclude": ["the_geom"],
    },
    "pluto": {
        "id": "64uk-42ks",
        "title": "PLUTO (tabular, one row per tax lot)",
        "format": "csv",
        "select": PLUTO_COLUMNS,
    },
    "nta": {
        "id": "9nt8-h7nd",
        "title": "2020 Neighborhood Tabulation Areas",
        "format": "geojson",
    },
}

# Release metadata shown on the site as "data as of". Socrata doesn't expose the
# PLUTO source dates (the *date columns are null), so they come from the 26v3 README.
RELEASES = {
    "pluto": {
        "version": "26v3",
        "released": "2026-11",
        "source_dates": {
            "zoning": "2026-09-30",
            "dof_tax_data": "2026-10-26",
            "tax_map": "2026-10-02",
            "lpc_landmarks": "2026-06-18",
        },
    },
    "housingdb": {
        "version": "26Q2",
        "covers_through": "2026-06-30",
    },
}

# The vertical-slice neighborhood used for hand validation (Phase 1).
SLICE_NTA = "BK0101"  # Greenpoint
