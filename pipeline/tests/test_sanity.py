"""Sanity checks on the real build output against DCP's published NTA summary (kyz5-72x5).

Skipped unless the download + build steps have run. Pipeline totals are not
checked yet: they don't match the summary (see docs/data-sources.md).
"""

from __future__ import annotations

import json

import pytest

from nychousing.config import PROCESSED, REPO, SLICE_NTA, WEB_DATA
from nychousing.stage import connect, latest_raw

HDB = PROCESSED / "hdb.parquet"


@pytest.fixture(scope="module")
def con():
    if not HDB.exists():
        pytest.skip("run `make build` first")
    try:
        summary = REPO / latest_raw("housingdb_nta")["file"]
    except SystemExit:
        pytest.skip("housingdb_nta not downloaded")
    c = connect()
    c.execute(f"CREATE VIEW hdb AS SELECT * FROM '{HDB}'")
    c.execute(f"CREATE VIEW summary AS SELECT * FROM read_csv('{summary}', header = true)")
    return c


def _years(con):
    cols = [r[0] for r in con.execute("DESCRIBE summary").fetchall()]
    return sorted(int(c[4:]) for c in cols if c.startswith("comp") and c[4:].isdigit())


def test_citywide_completions_match_dcp_summary(con):
    """DCP's summary also counts "4. Partially Completed" jobs in their first-CO year;
    we keep those in the pipeline (methodology.md §2). With them added back, the
    totals should match almost exactly (26Q2: 2010 differs by 3 units)."""
    for y in _years(con):
        ours, partial = con.execute(
            """SELECT coalesce(sum(classanet) FILTER (WHERE status_code = 5), 0),
                      coalesce(sum(classanet) FILTER (WHERE status_code = 4), 0)
               FROM hdb WHERE compltyear = ?""",
            [y],
        ).fetchone()
        theirs = con.execute(f"SELECT sum(comp{y}) FROM summary").fetchone()[0]
        assert ours + partial == pytest.approx(theirs, rel=0.002), f"{y}: ours {ours}+{partial} vs DCP {theirs}"
        assert ours == pytest.approx(theirs, rel=0.025), f"{y}: built-only {ours} vs DCP {theirs}"


def test_slice_nta_completions_match_dcp_summary(con):
    for y in _years(con):
        ours = con.execute(
            "SELECT coalesce(sum(classanet), 0) FROM hdb WHERE status_code IN (4, 5) AND compltyear = ? AND nta2020 = ?",
            [y, SLICE_NTA],
        ).fetchone()[0]
        theirs = con.execute(f"SELECT comp{y} FROM summary WHERE nta2010 = ?", [SLICE_NTA]).fetchone()[0]
        assert ours == pytest.approx(theirs, abs=max(5, 0.03 * abs(theirs))), f"{y}: {ours} vs {theirs}"


def test_web_output_shape():
    meta_path = WEB_DATA / "meta.json"
    if not meta_path.exists():
        pytest.skip("run `make build` first")
    index = json.loads((WEB_DATA / "ntas.json").read_text())
    assert len(index) == 262
    page = json.loads((WEB_DATA / "nta" / f"{SLICE_NTA}.json").read_text())
    assert page["name"] == "Greenpoint"
    assert page["capacity"]["pct_built_std"] > 0
    unassigned = json.loads(meta_path.read_text())["citywide"]["lot_nta_assignment"].get("unassigned", 0)
    assert unassigned < 2000, "too many lots without a neighborhood"


def test_web_points_have_real_coordinates():
    """Guard against rounding collapsing points (a bug caught in Phase 1 review)."""
    path = WEB_DATA / "nta" / f"{SLICE_NTA}.json"
    if not path.exists():
        pytest.skip("run `make build` first")
    page = json.loads(path.read_text())
    pts = [(p["lat"], p["lon"]) for p in page["pipeline"]["projects"] if p["lat"] is not None]
    pts += [(l["lat"], l["lon"]) for l in page["underused"]["lots"] if l["lat"] is not None]
    assert len(set(pts)) > 0.8 * len(pts), "points collapsed to the same location"
    for lat, lon in pts:
        assert 40.49 < lat < 40.92 and -74.27 < lon < -73.68, (lat, lon)


def test_index_per_1000_rates():
    path = WEB_DATA / "ntas.json"
    if not path.exists():
        pytest.skip("run `make build` first")
    row = next(r for r in json.loads(path.read_text()) if r["code"] == SLICE_NTA)
    # Greenpoint, 26Q2: +10,319 net homes since 2010; 20,381 homes in the 2020 Census
    assert row["homes_2020"] > 0
    assert row["built_per_1000"] == pytest.approx(1000 * row["built_net"] / row["homes_2020"], rel=1e-4)
    assert row["pipeline_late"] + row["pipeline_early"] == pytest.approx(row["pipeline_net"])
    missing = [r["code"] for r in json.loads(path.read_text()) if not r["non_residential"] and not r["homes_2020"]]
    assert not missing, f"residential NTAs without a 2020 housing count: {missing}"
