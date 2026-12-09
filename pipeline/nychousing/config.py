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
    "lotarea", "bldgarea", "resarea", "comarea", "areasource", "numbldgs", "numfloors", "unitsres",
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

DOBNOW_COLUMNS = [
    "job_filing_number", "filing_status", "job_type", "house_no", "street_name", "borough",
    "block", "lot", "bbl", "bin", "existing_dwelling_units", "proposed_dwelling_units",
    "proposed_no_of_stories", "request_legalization", "filing_date", "current_status_date",
    "approved_date", "first_permit_date", "signoff_date", "latitude", "longitude", "nta",
]

# D17: DOB NOW job types that can add or remove homes.
DOBNOW_JOB_TYPES = [
    "New Building",
    "ALT-CO - New Building with Existing Elements to Remain",
    "Alteration CO",
    "Full Demolition",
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
    "dobnow": {
        "id": "w9ak-ipjd",
        "title": "DOB NOW: Build – Job Application Filings (housing job types, filed after the Housing Database cutoff)",
        "format": "csv",
        "select": DOBNOW_COLUMNS,
        # filled in below from RELEASES (filings after the Housing Database cutoff)
        "where": None,
    },
    "mappluto": {
        # Lot polygons for map tiles and wide-street FAR. Not on Open Data with geometry (64uk-42ks has none).
        "id": "mappluto-26v3",
        "title": "MapPLUTO 26v3 (shapefile, DCP Bytes of the Big Apple)",
        "format": "url",
        "url": "https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/mappluto/nyc_mappluto_26v3_shp.zip",
        "ext": "zip",
        # ~150 MB. Lot polygons are also needed by the build for the wide-street rule (D22).
    },
    "nta": {
        "id": "9nt8-h7nd",
        "title": "2020 Neighborhood Tabulation Areas",
        "format": "geojson",
    },
    "zap": {
        # Land use applications (rezonings etc.); only discretionary actions (D23)
        "id": "hgx4-8ukb",
        "title": "Zoning Application Portal (ZAP) – Project Data",
        "format": "csv",
    },
    "zap_bbl": {
        "id": "2iga-a6mk",
        "title": "Zoning Application Portal (ZAP) – BBL",
        "format": "csv",
    },
    "acris_zoning": {
        # Combined zoning lots and development-rights transfers (O12 / D24). ACRIS Real Property
        # Master filtered by doc type, joined to Real Property Legals (lots).
        "id": "bnx9-e6tj",
        "legals_id": "8h5j-fqxa",
        "title": "ACRIS zoning lot, development rights and air rights documents, with their lots",
        "format": "acris_zoning",
        "doc_types": ["ZONE", "DEVR", "AIRRIGHT"],
        # Socrata throttles this pull from CI runners, so the deploy reads a copy on R2, refreshed
        # monthly by .github/workflows/refresh-acris.yml (or `make acris`). D24.
        "mirror": "raw/acris_zoning.csv",
    },
    "streets": {
        # Mapped street widths (City Map) for the wide-street FAR rule, ZR 23-22 (D22)
        "id": "g6zj-tzgn",
        "title": "Digital City Map street centerlines (DCM_StreetCenterLine)",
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
    "dobnow": {
        # live dataset, updated daily by DOB; we pull it weekly (D20)
        "filed_after": "2026-06-30",
    },
}

# The vertical-slice neighborhood used for hand validation (Phase 1).
SLICE_NTA = "BK0101"  # Greenpoint

DATASETS["dobnow"]["where"] = (
    "job_type in (" + ", ".join(f"'{t}'" for t in DOBNOW_JOB_TYPES) + ")"
    f" AND filing_date > '{RELEASES['housingdb']['covers_through']}'"
)
