"""Metric calculations against hand-computed examples (methodology.md §1-§4).

Each fixture row has a comment with the arithmetic it is checking.
"""

from __future__ import annotations

import json

import pytest

from nychousing import metrics
from nychousing.stage import assign_lot_nta, connect, stage_housingdb, stage_nta

LOT_COLS = (
    "bbl", "nta2020", "zonedist1", "residfar", "affresfar", "lotarea", "bldgarea", "numbldgs",
    "numfloors", "areasource", "landuse", "bldgclass", "ownername", "ownertype", "plutomapid",
    "lottype", "landmark", "histdist", "ltdheight", "splitzone", "edesignum",
)


def lot(bbl, nta, **kw):
    d = dict(
        bbl=bbl, nta2020=nta, zonedist1="R6", residfar=2.0, affresfar=None, lotarea=2500.0,
        bldgarea=0.0, numbldgs=0.0, numfloors=0.0, areasource="2", landuse="04", bldgclass="S9",
        ownername="PRIVATE OWNER", ownertype=None, plutomapid="1", lottype="5", landmark=None,
        histdist=None, ltdheight=None, splitzone="N", edesignum=None,
    )
    d.update(kw)
    return tuple(d[c] for c in LOT_COLS)


LOTS = [
    # --- NTA X1: capacity (§3) ---
    # eligible: std 2.0*2500=5000, aff 2.4*2500=6000, built 4125
    lot("3000010001", "X1", residfar=2.0, affresfar=2.4, bldgarea=4125.0, numbldgs=1.0),
    # eligible: affresfar null -> falls back to residfar: std = aff = 3*10000 = 30000, built 6000
    lot("3000010002", "X1", residfar=3.0, lotarea=10000.0, bldgarea=6000.0, numbldgs=1.0),
    # NYCHA -> excluded
    lot("3000010003", "X1", residfar=3.0, lotarea=50000.0, bldgarea=100000.0, numbldgs=5.0,
        ownername="NYC HOUSING AUTHORITY"),
    # BldgArea 0 with buildings -> area unknown -> excluded
    lot("3000010004", "X1", bldgarea=0.0, numbldgs=2.0),
    # land use 09 (open space) -> excluded
    lot("3000010005", "X1", landuse="09", bldgclass="Q1"),
    # zoned PARK -> excluded
    lot("3000010006", "X1", zonedist1="PARK"),
    # split lot: ResidFAR 0 but AffResFAR > 0 -> partly residential, not in totals
    lot("3000010007", "X1", zonedist1="M1-1", residfar=0.0, affresfar=2.0),
    # AffResFAR < ResidFAR -> use ResidFAR: std = aff = 4*1000 = 4000, built 1000
    lot("3000010008", "X1", residfar=4.0, affresfar=3.6, lotarea=1000.0, bldgarea=1000.0, numbldgs=1.0),
    # not in MapPLUTO (PLUTOMapID 3) -> excluded
    lot("3000010009", "X1", plutomapid="3", bldgarea=100.0, numbldgs=1.0),
    # Z9 miscellaneous (no land-use code; e.g. federal park land) -> excluded
    lot("3000010010", "X1", landuse=None, bldgclass="Z9", lotarea=100000.0),
    # R0 condo billing lot (also no land-use code) -> stays in: std = 2*1000, built 1500
    lot("3000010011", "X1", landuse=None, bldgclass="R0", lotarea=1000.0, bldgarea=1500.0, numbldgs=1.0),

    # --- NTA X2: underused lots (§4) ---
    # vacant V0, 5000 sf, unused = 2*5000 - 0 = 10000
    lot("3000020001", "X2", bldgclass="V0", landuse="11", lotarea=5000.0, areasource="4"),
    # V5 (school site) -> government vacant, excluded
    lot("3000020002", "X2", bldgclass="V5", landuse="11", lotarea=5000.0),
    # G7 surface parking, 2500 sf
    lot("3000020003", "X2", bldgclass="G7", landuse="10", lotarea=2500.0),
    # G7 but under 2000 sf -> excluded
    lot("3000020004", "X2", bldgclass="G7", landuse="10", lotarea=1500.0),
    # E1 warehouse, 1 floor, pct = 5000/(3*10000) = 16.7% < 25% -> underused; unused = 25000
    lot("3000020005", "X2", bldgclass="E1", landuse="06", residfar=3.0, lotarea=10000.0,
        bldgarea=5000.0, numbldgs=1.0, numfloors=1.0),
    # E1 warehouse, 3 floors -> not low-rise
    lot("3000020006", "X2", bldgclass="E1", landuse="06", residfar=3.0, lotarea=10000.0,
        bldgarea=5000.0, numbldgs=1.0, numfloors=3.0),
    # K1 retail pct = 2400/8000 = 30% -> not underused
    lot("3000020007", "X2", bldgclass="K1", landuse="05", lotarea=4000.0, bldgarea=2400.0,
        numbldgs=1.0, numfloors=1.0),
    # G2 auto repair pct = 1600/8000 = 20% -> underused; unused = 6400
    lot("3000020008", "X2", bldgclass="G2", landuse="07", lotarea=4000.0, bldgarea=1600.0,
        numbldgs=1.0, numfloors=1.0),
    # V1 vacant but has an active new-building job -> excluded, has_active_nb
    lot("3000020009", "X2", bldgclass="V1", landuse="11", lotarea=4000.0),
    # alley lot -> excluded
    lot("3000020010", "X2", bldgclass="V0", landuse="11", lotarea=4000.0, lottype="8"),
    # M district, housing not allowed -> not underused
    lot("3000020011", "X2", bldgclass="V0", landuse="11", lotarea=4000.0, zonedist1="M1-1", residfar=0.0),
    # vacant, but a recent DOB NOW new-building filing sits on it -> excluded
    lot("3000020013", "X2", bldgclass="V0", landuse="11", lotarea=4000.0),
    # G1 garage, 3000 sf, city-owned + landmark flags
    lot("3000020012", "X2", bldgclass="G1", landuse="10", lotarea=3000.0, bldgarea=6000.0,
        numbldgs=1.0, numfloors=2.0, ownertype="C", landmark="INDIVIDUAL LANDMARK"),
]

# --- NTA X3: wide-street adjustment (§3, D22) ---
# Share of each lot within 100 ft of a 75 ft+ street, as streets.stage_wide_streets() would measure it.
LOTS += [
    # R6, all within reach of a wide street: QH 3.00 > HF 2.43 -> std 3.0*10000 = 30000; aff 3.9 -> 39000
    lot("3000030001", "X3", residfar=2.43, affresfar=3.9, lotarea=10000.0, bldgarea=24300.0, numbldgs=1.0),
    # R6, narrow street: QH 2.20 < HF 2.43 -> keep 2.43*10000 = 24300 (100% built)
    lot("3000030002", "X3", residfar=2.43, affresfar=3.9, lotarea=10000.0, bldgarea=24300.0, numbldgs=1.0),
    # R6, half the lot near a wide street: 0.5*3.0 + 0.5*2.2 = 2.6 > 2.43 -> 26000
    lot("3000030003", "X3", residfar=2.43, affresfar=3.9, lotarea=10000.0, bldgarea=13000.0, numbldgs=1.0),
    # mixed-use district M1-2/R6 uses R6 rules: wide -> 3.0*1000 = 3000
    lot("3000030004", "X3", zonedist1="M1-2/R6", residfar=2.43, affresfar=3.9, lotarea=1000.0,
        bldgarea=1500.0, numbldgs=1.0),
    # R8A is contextual (one FAR whatever the street): stays 6.02*1000 = 6020 even on a wide street
    lot("3000030005", "X3", zonedist1="R8A", residfar=6.02, affresfar=7.2, lotarea=1000.0,
        bldgarea=6020.0, numbldgs=1.0),
    # R8 on a wide street: 7.20*1000 = 7200; AffResFAR 7.2 is not above it -> aff = 7200
    lot("3000030006", "X3", zonedist1="R8", residfar=6.02, affresfar=7.2, lotarea=1000.0,
        bldgarea=3600.0, numbldgs=1.0),
]
# --- NTA X4: combined zoning lots (D24) ---
LOTS += [
    # A: vacant 2000 sf, allowed 2.0*2000 = 4000, built 0 -> underused on its own
    lot("3000040001", "X4", bldgclass="V0", landuse="11", lotarea=2000.0, areasource="4"),
    # B: neighbor built 20000 on 5000 sf (allowed 10000) -> 200% on its own
    lot("3000040002", "X4", lotarea=5000.0, bldgarea=20000.0, numbldgs=1.0),
    # C: vacant 3000 sf; only in an OLD zoning lot doc with A, later re-described alone -> stays separate
    lot("3000040003", "X4", bldgclass="V0", landuse="11", lotarea=3000.0, areasource="4"),
    # D, E: linked by a development-rights transfer; D vacant 2500 (allowed 5000), E built 1000 on 2500
    lot("3000040004", "X4", bldgclass="V0", landuse="11", lotarea=2500.0, areasource="4"),
    lot("3000040005", "X4", lotarea=2500.0, bldgarea=1000.0, numbldgs=1.0),
]
ACRIS = [  # document_id, doc_type, recorded, raw_bbl, bbl
    ("Z_OLD", "ZONE", "2010-01-01", "3000040001", "3000040001"),
    ("Z_OLD", "ZONE", "2010-01-01", "3000040003", "3000040003"),
    ("Z_NEW", "ZONE", "2020-01-01", "3000040001", "3000040001"),
    ("Z_NEW", "ZONE", "2020-01-01", "3000040002", "3000040002"),
    ("Z_C", "ZONE", "2015-01-01", "3000040003", "3000040003"),
    ("DEV1", "DEVR", "2018-01-01", "3000040004", "3000040004"),
    ("DEV1", "DEVR", "2018-01-01", "3000040005", "3000040005"),
    ("Z_X", "ZONE", "2019-01-01", "3999999999", None),  # unmatched lot
]

LOT_WIDE = [
    ("3000030001", 1.0), ("3000030002", 0.0), ("3000030003", 0.5), ("3000030004", 1.0),
    ("3000030005", 1.0), ("3000030006", 1.0),
]

HDB_COLS = ("job_number", "job_type", "status_code", "compltyear", "permityear", "classanet", "bbl", "nta2020")
HDB = [
    ("100000001", "New Building", 5, 2020, 2018, 100.0, "3000010001", "X1"),
    ("100000002", "Alteration", 5, 2020, 2019, 5.0, "3000010002", "X1"),
    ("100000003", "Demolition", 5, 2020, 2020, -10.0, "3000010002", "X1"),
    ("100000004", "New Building", 5, 2021, None, 50.0, "3000010008", "X1"),
    ("100000005", "New Building", 9, None, None, 200.0, "3000010008", "X1"),  # withdrawn
    ("100000006", "New Building", 1, None, None, 30.0, "3000010004", "X1"),
    ("100000007", "New Building", 2, None, None, 20.0, "3000010005", "X1"),
    ("100000008", "New Building", 3, None, 2022, 40.0, "3000010006", "X1"),
    ("100000009", "New Building", 4, None, 2021, 60.0, "3000010007", "X1"),
    ("100000010", "Demolition", 3, None, 2022, -5.0, "3000010006", "X1"),
    ("B00000011", "New Building", 3, None, 2025, 10.0, "3000020009", "X2"),
]


DOB_COLS = ("job_filing_number", "base_job", "filing_kind", "filing_seq", "filing_status", "job_type",
            "address", "bbl", "existing_units", "proposed_units", "request_legalization", "filing_date", "nta_name")


def dob(num, kind, seq, status, jtype="New Building", ex=None, prop=None, filed="2026-08-01",
        bbl=None, legal=None, nta="Fixtureville"):
    return (f"{num}-{kind}{seq}", num, kind, seq, status, jtype, f"{num} MAIN ST", bbl, ex, prop, legal, filed, nta)


CUTOFF = "2026-06-30"
DOBNOW = [
    # B00000101: stage from -I1 (Approved -> under review); units from latest APPROVED amendment (60),
    # not the unapproved P2 (90) or the later -S1 work filing
    dob("B00000101", "I", 1, "Approved", prop=50.0),
    dob("B00000101", "P", 1, "Approved", prop=60.0),
    dob("B00000101", "P", 2, "Objections", prop=90.0),
    dob("B00000101", "S", 1, "Plan Examiner Review", prop=50.0),
    # filed before the Housing Database cutoff -> excluded
    dob("B00000102", "I", 1, "Approved", prop=20.0, filed="2026-01-15"),
    # demolition, permitted, net -3; no NTA name -> NTA from the PLUTO lot (X2)
    dob("B00000103", "I", 1, "Permit Entire", jtype="Full Demolition", ex=3.0, prop=0.0, bbl="3000020001", nta=None),
    dob("B00000104", "I", 1, "Filing Withdrawn", jtype="Alteration CO", ex=1.0, prop=3.0),          # hidden
    dob("B00000105", "I", 1, "On Hold – Administrative Action", jtype="Alteration CO", ex=1.0, prop=3.0),  # hidden
    dob("B00000106", "I", 1, "Approved", jtype="Alteration CO", ex=1.0, prop=3.0, legal="Yes"),     # legalization
    dob("B00000107", "I", 1, "CO Issued", prop=8.0),                                                # complete
    dob("B00000108", "I", 1, "Approved", jtype="Alteration CO", ex=2.0, prop=2.0),                  # net 0
    dob("B00000011", "I", 1, "Approved", prop=10.0),                                                # already in HDB
    # unmapped status -> under review (and reported); new building on lot 3000020013
    dob("B00000110", "I", 1, "Some New Status", prop=10.0, bbl="3000020013", nta=None),
]


@pytest.fixture()
def con():
    c = connect()
    c.execute(
        """CREATE TABLE lots (bbl VARCHAR, nta2020 VARCHAR, zonedist1 VARCHAR, residfar DOUBLE,
           affresfar DOUBLE, lotarea DOUBLE, bldgarea DOUBLE, numbldgs DOUBLE, numfloors DOUBLE,
           areasource VARCHAR, landuse VARCHAR, bldgclass VARCHAR, ownername VARCHAR,
           ownertype VARCHAR, plutomapid VARCHAR, lottype VARCHAR, landmark VARCHAR,
           histdist VARCHAR, ltdheight VARCHAR, splitzone VARCHAR, edesignum VARCHAR)"""
    )
    c.executemany(f"INSERT INTO lots VALUES ({', '.join('?' * len(LOT_COLS))})", LOTS)
    c.execute("CREATE TABLE acris_zl (document_id VARCHAR, doc_type VARCHAR, recorded DATE, raw_bbl VARCHAR, bbl VARCHAR)")
    c.executemany("INSERT INTO acris_zl VALUES (?, ?, ?, ?, ?)", ACRIS)
    c.execute("CREATE TABLE lot_wide (bbl VARCHAR, wide_frac DOUBLE)")
    c.executemany("INSERT INTO lot_wide VALUES (?, ?)", LOT_WIDE)
    c.execute(
        """CREATE TABLE hdb (job_number VARCHAR, job_type VARCHAR, status_code INTEGER,
           compltyear INTEGER, permityear INTEGER, classanet DOUBLE, bbl VARCHAR, nta2020 VARCHAR)"""
    )
    c.executemany(f"INSERT INTO hdb VALUES ({', '.join('?' * len(HDB_COLS))})", HDB)
    c.execute("CREATE TABLE nta (nta2020 VARCHAR, ntaname VARCHAR)")
    c.execute("INSERT INTO nta VALUES ('X1', 'Fixtureville'), ('X2', 'Otherplace')")
    c.execute(
        """CREATE TABLE dobnow (job_filing_number VARCHAR, base_job VARCHAR, filing_kind VARCHAR,
           filing_seq INTEGER, filing_status VARCHAR, job_type VARCHAR, address VARCHAR, bbl VARCHAR,
           existing_units DOUBLE, proposed_units DOUBLE, request_legalization VARCHAR, filing_date DATE,
           nta_name VARCHAR, first_permit_date DATE, floors DOUBLE, latitude DOUBLE, longitude DOUBLE)"""
    )
    c.executemany(
        f"INSERT INTO dobnow ({', '.join(DOB_COLS)}) VALUES ({', '.join('?' * len(DOB_COLS))})", DOBNOW
    )
    c.execute("CREATE TABLE unmapped AS SELECT unnest(?::VARCHAR[]) AS status", [metrics.run_all(c, CUTOFF)])
    return c


def q1(con, sql, params=None):
    return con.execute(sql, params or []).fetchone()


def test_capacity_neighborhood_is_floor_area_weighted(con):
    r = q1(con, """SELECT eligible_lots, built_area, allowed_std_area, allowed_aff_area,
                          pct_built_std, pct_built_aff, extra_aff_pct, partly_residential_lots
                   FROM nta_capacity WHERE nta2020 = 'X1'""")
    eligible, built, std, aff, pct_std, pct_aff, extra, partly = r
    assert eligible == 4
    assert built == 4125 + 6000 + 1000 + 1500 == 12625
    assert std == 5000 + 30000 + 4000 + 2000 == 41000
    assert aff == 6000 + 30000 + 4000 + 2000 == 42000
    assert pct_std == pytest.approx(12625 / 41000)  # 30.8%
    assert pct_aff == pytest.approx(12625 / 42000)  # 30.1%
    assert extra == pytest.approx(42000 / 41000 - 1)  # +2.4% more room with affordable housing
    assert partly == 1


def test_capacity_per_lot_affordable_fallbacks(con):
    rows = dict(con.execute(
        "SELECT bbl, allowed_aff_area FROM lot_metrics WHERE bbl IN ('3000010002','3000010008')"
    ).fetchall())
    assert rows["3000010002"] == 30000  # null AffResFAR -> ResidFAR
    assert rows["3000010008"] == 4000   # AffResFAR < ResidFAR -> ResidFAR


def test_underused_categories(con):
    cats = dict(con.execute(
        "SELECT bbl, underused_category FROM lot_metrics WHERE nta2020 = 'X2'"
    ).fetchall())
    assert cats == {
        "3000020001": "vacant",
        "3000020002": None,  # V5 government site
        "3000020003": "surface_parking",
        "3000020004": None,  # < 2,000 sf
        "3000020005": "warehouse",
        "3000020006": None,  # 3 floors
        "3000020007": None,  # 30% built
        "3000020008": "lowrise_retail_auto",
        "3000020009": None,  # active new building
        "3000020010": None,  # alley lot
        "3000020011": None,  # housing not allowed
        "3000020012": "parking_garage",
        "3000020013": None,  # recent DOB NOW new building
    }
    assert q1(con, "SELECT has_active_nb FROM lot_metrics WHERE bbl = '3000020009'")[0] is True


def test_underused_summary(con):
    s = {r[0]: r[1:] for r in con.execute(
        "SELECT category, lots, acres, unused_area FROM nta_underused WHERE nta2020 = 'X2'"
    ).fetchall()}
    assert s["vacant"] == (1, pytest.approx(5000 / 43560), 10000)
    assert s["surface_parking"][0] == 1
    assert s["warehouse"][2] == 25000  # 3*10000 - 5000
    assert s["lowrise_retail_auto"][2] == 6400  # 2*4000 - 1600
    assert s["parking_garage"][2] == 0  # 2*3000 - 6000 -> floored at 0


def test_flags(con):
    r = q1(con, "SELECT flag_city_owned, flag_landmark FROM lot_metrics WHERE bbl = '3000020012'")
    assert r == (True, True)


def test_built_by_year(con):
    rows = {r[0]: r[1:] for r in con.execute(
        "SELECT year, new_building, alteration, demolition, net FROM nta_built WHERE nta2020 = 'X1'"
    ).fetchall()}
    assert rows[2020] == (100, 5, -10, 95)
    assert rows[2021] == (50, None, None, 50)
    assert set(rows) == {2020, 2021}  # withdrawn job never counted


def test_pipeline_by_stage(con):
    rows = dict(con.execute(
        "SELECT status_code, net FROM nta_pipeline WHERE nta2020 = 'X1'"
    ).fetchall())
    assert rows == {1: 30, 2: 20, 3: 35, 4: 60}  # status 3: 40 - 5 demolition


def test_permits_by_year(con):
    rows = dict(con.execute(
        "SELECT year, net FROM nta_permits WHERE nta2020 = 'X1'"
    ).fetchall())
    # status 3-5 only; status 1/2/9 jobs never counted
    assert rows == {2018: 100, 2019: 5, 2020: -10, 2021: 60, 2022: 35}


def test_stage_housingdb_parses_real_formats(tmp_path):
    csv = tmp_path / "hdb.csv"
    csv.write_text(
        "job_number,job_type,job_status,compltyear,permityear,classainit,classaprop,classanet,"
        "units_co,boro,bin,bbl,addressnum,addressst,datefiled,datepermit,datelstupd,datecomplt,"
        "floorsinit,floorsprop,nta2020,ntaname20,latitude,longitude,version,hpdaffrdbl\n"
        "B00477856,New Building,3. Permitted for Construction,,2022,0,12,12,,3,,3026850001.00000000,"
        "1,MAIN ST,2021-03-17T00:00:00.000,2022-01-02T00:00:00.000,,,,4,BK0101,Greenpoint,40.7,-73.9,26Q2.1,\n"
        "500587750,Alteration,5. Completed Construction,2024.0,2023,4,6,2,,5,,5000010001,"
        "2,ELM ST,2020-01-01T00:00:00.000,,,2024-05-01T00:00:00.000,,,SI0101,X,40.6,-74.1,26Q2.1,\n"
    )
    c = connect()
    stage_housingdb(c, str(csv))
    r = c.execute("SELECT job_number, status_code, compltyear, bbl, classanet FROM hdb ORDER BY 1").fetchall()
    assert r == [
        ("500587750", 5, 2024, "5000010001", 2.0),
        ("B00477856", 3, None, "3026850001", 12.0),
    ]


def test_lot_nta_spatial_join_with_tract_fallback(tmp_path):
    square = {"type": "FeatureCollection", "features": [{
        "type": "Feature",
        "properties": {"nta2020": "BK0101", "ntaname": "Greenpoint", "boroname": "Brooklyn",
                       "ntaabbrev": "Grnpt", "ntatype": "0", "cdta2020": "BK01", "cdtaname": "BK01"},
        "geometry": {"type": "Polygon", "coordinates": [[[-74.0, 40.7], [-73.9, 40.7], [-73.9, 40.8],
                                                          [-74.0, 40.8], [-74.0, 40.7]]]},
    }]}
    path = tmp_path / "nta.geojson"
    path.write_text(json.dumps(square))
    c = connect()
    stage_nta(c, str(path))
    c.execute("CREATE TABLE pluto (bbl VARCHAR, bct2020 VARCHAR, latitude DOUBLE, longitude DOUBLE)")
    c.executemany("INSERT INTO pluto VALUES (?, ?, ?, ?)", [
        ("3000010001", "3057100", 40.75, -73.95),  # inside
        ("3000010002", "3057100", None, None),     # no coords -> tract fallback
        ("3000010003", "3057100", 40.75, -73.80),  # outside (pier) -> tract fallback
        ("3000010004", "3999999", 40.75, -73.80),  # outside, unknown tract -> unassigned
    ])
    stats = assign_lot_nta(c)
    got = dict(c.execute("SELECT bbl, nta2020 FROM lots").fetchall())
    assert got == {"3000010001": "BK0101", "3000010002": "BK0101", "3000010003": "BK0101", "3000010004": None}
    assert stats == {"spatial": 1, "tract": 2, "unassigned": 1}
    # projected coordinates are in NY State Plane feet, not degrees
    x = c.execute("SELECT x_2263 FROM lots WHERE bbl = '3000010001'").fetchone()[0]
    assert 900_000 < x < 1_100_000


def test_recent_filings(con):
    got = {r[0]: r[1:] for r in con.execute("SELECT job, stage, units, nta2020 FROM recent").fetchall()}
    assert got == {
        "B00000101": ("under_review", 60, "X1"),
        "B00000103": ("permitted", -3, "X2"),
        "B00000110": ("under_review", 10, "X2"),
    }
    assert con.execute("SELECT list(status) FROM unmapped").fetchone()[0] == ["Some New Status"]


def test_recent_new_building_excludes_underused_lot(con):
    assert con.execute("SELECT has_active_nb FROM lot_metrics WHERE bbl = '3000020013'").fetchone()[0] is True


def test_wide_street_adjustment(con):
    rows = dict(
        (r[0], r[1:]) for r in con.execute(
            """SELECT bbl, allowed_std_area, allowed_aff_area, pct_built_std FROM lot_metrics
               WHERE nta2020 = 'X3' ORDER BY bbl"""
        ).fetchall()
    )
    assert rows["3000030001"][0] == pytest.approx(30000)
    assert rows["3000030001"][1] == pytest.approx(39000)
    assert rows["3000030001"][2] == pytest.approx(24300 / 30000)  # 81%, not 100%
    assert rows["3000030002"][0] == pytest.approx(24300)
    assert rows["3000030002"][2] == pytest.approx(1.0)
    assert rows["3000030003"][0] == pytest.approx(26000)
    assert rows["3000030004"][0] == pytest.approx(3000)
    assert rows["3000030005"][0] == pytest.approx(6020)
    assert rows["3000030006"][0] == pytest.approx(7200)
    assert rows["3000030006"][1] == pytest.approx(7200)
    r = q1(con, "SELECT allowed_std_area FROM nta_capacity WHERE nta2020 = 'X3'")
    assert r[0] == pytest.approx(30000 + 24300 + 26000 + 3000 + 6020 + 7200)


def test_combined_zoning_lots(con):
    sites = {r[0]: r[1:] for r in con.execute(
        "SELECT bbl, site_id, site_lots, site_built, site_allowed, site_pct FROM combined_sites ORDER BY bbl").fetchall()}
    # A+B (the old A+C doc was replaced by C's own later description): built 20000 / allowed 4000+10000
    assert sites["3000040001"] == ("3000040001", 2, 20000, 14000, pytest.approx(20000 / 14000))
    assert sites["3000040002"][0] == "3000040001"
    assert "3000040003" not in sites
    # D+E via development rights: 1000 / (5000+5000) = 10%
    assert sites["3000040004"] == ("3000040004", 2, 1000, 10000, pytest.approx(0.1))
    cats = dict(con.execute("SELECT bbl, underused_category FROM lot_metrics WHERE nta2020 = 'X4'").fetchall())
    assert cats["3000040001"] is None  # site already 143% built -> dropped
    assert cats["3000040003"] == "vacant"
    assert cats["3000040004"] == "vacant"  # site only 10% built -> stays
    assert q1(con, "SELECT count(*) FROM lot_metrics WHERE in_used_site")[0] == 1
