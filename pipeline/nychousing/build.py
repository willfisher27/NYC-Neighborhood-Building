"""Build processed data and the static JSON the website reads.

Usage:
    python -m nychousing.build

Writes:
    data/processed/lot_metrics.parquet, hdb.parquet      (full detail, gitignored)
    web/public/data/meta.json                            (sources, versions, dates)
    web/public/data/ntas.json                            (one row per NTA, headline numbers)
    web/public/data/nta/<NTA>.json                       (everything one neighborhood page needs)
"""

from __future__ import annotations

import datetime as dt
import json
import math
import shutil
import sys

from . import metrics, tiles, zoning_changes
from .download import _load_env
from .config import PROCESSED, RELEASES, WEB_DATA
from .stage import connect, stage_all


def _clean(v):
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        # keep coordinate precision (~10 cm); large areas/counts don't need decimals
        return round(v, 6) if abs(v) < 1000 else round(v, 1)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return v


def rows(con, sql: str, params: list | None = None) -> list[dict]:
    cur = con.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    return [{c: _clean(v) for c, v in zip(cols, r)} for r in cur.fetchall()]


def one(con, sql: str, params: list | None = None) -> dict | None:
    r = rows(con, sql, params)
    return r[0] if r else None


def nta_payload(con, code: str, years: list[int]) -> dict:
    info = one(
        con,
        """SELECT nta2020 AS code, ntaname AS name, boroname AS borough, ntatype,
                  cdta2020, cdtaname,
                  ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.00003)) AS boundary
           FROM nta WHERE nta2020 = ?""",
        [code],
    )
    info["boundary"] = json.loads(info["boundary"])

    built = {r["year"]: r for r in rows(con, "SELECT * EXCLUDE (nta2020) FROM nta_built WHERE nta2020 = ?", [code])}
    series, cum = [], 0.0
    for y in years:
        r = built.get(y, {})
        net = r.get("net") or 0
        cum += net
        series.append({
            "year": y,
            "new_building": r.get("new_building") or 0,
            "alteration": r.get("alteration") or 0,
            "demolition": r.get("demolition") or 0,
            "net": net,
            "cumulative": cum,
        })

    permits = {r["year"]: r for r in rows(con, "SELECT * EXCLUDE (nta2020) FROM nta_permits WHERE nta2020 = ?", [code])}
    permit_series = [{"year": y, "net": (permits.get(y) or {}).get("net") or 0,
                      "jobs": (permits.get(y) or {}).get("jobs") or 0} for y in years]

    stage_rows = {r["status_code"]: r for r in rows(con, "SELECT * FROM nta_pipeline WHERE nta2020 = ?", [code])}
    stages = []
    for sc in (1, 2, 3, 4):
        key, label = metrics.STAGES[sc]
        r = stage_rows.get(sc, {})
        stages.append({"stage": key, "label": label, "units": r.get("net") or 0, "jobs": r.get("jobs") or 0})

    projects = rows(
        con,
        """SELECT job_number AS job, job_type AS type, status_code, address, bbl,
                  classanet AS units, hpdaffrdbl AS affordable_units,
                  datefiled AS filed, datepermit AS permitted, floorsprop AS floors,
                  round(latitude, 6) AS lat, round(longitude, 6) AS lon
           FROM hdb
           WHERE nta2020 = ? AND status_code BETWEEN 1 AND 4 AND classanet <> 0
           ORDER BY abs(classanet) DESC, job_number""",
        [code],
    )
    for p in projects:
        p["stage"] = metrics.STAGES[p.pop("status_code")][0]

    recent_rows = {r["stage"]: r for r in rows(con, "SELECT * FROM nta_recent WHERE nta2020 = ?", [code])}
    recent_stages = [
        {"stage": k, "label": label, "units": (recent_rows.get(k) or {}).get("net") or 0,
         "jobs": (recent_rows.get(k) or {}).get("jobs") or 0}
        for k, label in metrics.RECENT_STAGES.items()
    ]
    recent_projects = rows(
        con,
        """SELECT job, type, stage, address, bbl, units, filed, permitted, floors,
                  round(latitude, 6) AS lat, round(longitude, 6) AS lon
           FROM recent WHERE nta2020 = ?
           ORDER BY abs(units) DESC, job""",
        [code],
    )

    capacity = one(con, "SELECT * EXCLUDE (nta2020) FROM nta_capacity WHERE nta2020 = ?", [code]) or {}

    summary = {r["category"]: r for r in rows(con, "SELECT * EXCLUDE (nta2020) FROM nta_underused WHERE nta2020 = ?", [code])}
    underused_summary = [
        {"category": k, "label": label, **{f: (summary.get(k) or {}).get(f) or 0 for f in ("lots", "acres", "unused_area")}}
        for k, label in metrics.UNDERUSED_CATEGORIES.items()
    ]
    underused_lots = rows(
        con,
        """SELECT bbl, address, underused_category AS category, bldgclass, zonedist1,
                  lotarea, built_area, round(allowed_std_area) AS allowed_area,
                  round(greatest(allowed_std_area - built_area, 0)) AS unused_area,
                  pct_built_std AS pct_built, numfloors,
                  flag_landmark, flag_histdist, flag_edesig, flag_city_owned,
                  round(latitude, 6) AS lat, round(longitude, 6) AS lon
           FROM lot_metrics
           WHERE nta2020 = ? AND underused_category IS NOT NULL
           ORDER BY unused_area DESC""",
        [code],
    )
    rezonings = rows(
        con,
        """SELECT project_id AS id, name, brief, stage, approved, certified, filed, mih, city_plan,
                  after_pluto, lots
           FROM nta_rezonings WHERE nta2020 = ?
           ORDER BY CASE stage WHEN 'in_review' THEN 0 WHEN 'filed' THEN 1 ELSE 2 END,
                    approved DESC NULLS LAST, lots DESC""",
        [code],
    )
    excluded_nb = one(
        con, "SELECT count(*) AS n FROM lot_metrics WHERE nta2020 = ? AND has_active_nb", [code]
    )["n"]
    excluded_site = one(
        con, "SELECT count(*) AS n FROM lot_metrics WHERE nta2020 = ? AND in_used_site", [code]
    )["n"]

    return {
        **info,
        "built": {"series": series, "total": cum},
        "permits": permit_series,
        "pipeline": {
            "stages": stages,
            "early_units": sum(s["units"] for s in stages[:2]),
            "late_units": sum(s["units"] for s in stages[2:]),
            "projects": projects,
        },
        "recent": {
            "stages": recent_stages,
            "total": sum(x["units"] for x in recent_stages),
            "projects": recent_projects,
        },
        "capacity": capacity,
        "zoning_changes": {
            "fast_track": (info.get("cdta2020") or "") in zoning_changes.FAST_TRACK["cdtas"],
            "rezonings": rezonings,
        },
        "underused": {
            "summary": underused_summary,
            "lots": underused_lots,
            "excluded_active_new_building": excluded_nb,
            "excluded_combined_site": excluded_site,
        },
    }


NEAR_CELL_FT = 5280  # nearby files: 1-mile grid cells in NY State Plane feet (EPSG:2263)


def write_nearby(con) -> dict:
    """§5 address lookup: projects + underused lots in 1-mile grid cells (web/public/data/near/X_Y.json).

    The browser loads the cells around an address and keeps points within the radius
    (Euclidean distance in EPSG:2263 feet, D14). Points carry x/y in feet plus lat/lon for the map.
    """
    xy = """round(ST_X(ST_Transform(ST_Point(longitude, latitude), 'EPSG:4326', 'EPSG:2263'))) AS x,
            round(ST_Y(ST_Transform(ST_Point(longitude, latitude), 'EPSG:4326', 'EPSG:2263'))) AS y"""
    kinds = {
        "pipeline": f"""
            SELECT job_number AS job, job_type AS type, status_code, address, bbl,
                   classanet AS units, hpdaffrdbl AS affordable_units, datefiled AS filed,
                   round(latitude, 6) AS lat, round(longitude, 6) AS lon, {xy}
            FROM hdb
            WHERE status_code BETWEEN 1 AND 4 AND classanet <> 0 AND latitude IS NOT NULL""",
        "recent": f"""
            SELECT job, type, stage, address, bbl, units, filed,
                   round(latitude, 6) AS lat, round(longitude, 6) AS lon, {xy}
            FROM recent WHERE latitude IS NOT NULL""",
        "underused": """
            SELECT bbl, address, underused_category AS category, zonedist1, lotarea,
                   round(greatest(allowed_std_area - built_area, 0)) AS unused_area,
                   pct_built_std AS pct_built,
                   round(latitude, 6) AS lat, round(longitude, 6) AS lon,
                   round(x_2263) AS x, round(y_2263) AS y
            FROM lot_metrics WHERE underused_category IS NOT NULL AND x_2263 IS NOT NULL""",
        # §6: lots in a rezoning (one point per project x lot)
        "rezoning": """
            SELECT r.project_id AS id, p.name, p.stage, p.approved, p.mih, r.after_pluto, r.bbl,
                   round(m.latitude, 6) AS lat, round(m.longitude, 6) AS lon,
                   round(m.x_2263) AS x, round(m.y_2263) AS y
            FROM rezoning_lots r JOIN zap_projects p USING (project_id) JOIN lot_metrics m USING (bbl)
            WHERE m.x_2263 IS NOT NULL""",
        # D24: lots in a combined zoning lot / development-rights transfer (lot page)
        "zoning_lot": """
            SELECT c.bbl, c.site_id, c.site_lots, c.site_built, round(c.site_allowed) AS site_allowed,
                   c.site_pct, c.recorded, c.doc_types, c.members,
                   round(m.x_2263) AS x, round(m.y_2263) AS y
            FROM combined_sites c JOIN lot_metrics m USING (bbl)
            WHERE m.x_2263 IS NOT NULL""",
        # §3: completed new buildings with HPD-counted affordable homes (explains use of the affordable limit)
        "affordable": """
            SELECT h.bbl, sum(h.hpdaffrdbl) AS affordable_units, max(h.compltyear) AS year,
                   round(any_value(m.x_2263)) AS x, round(any_value(m.y_2263)) AS y
            FROM hdb h JOIN lot_metrics m USING (bbl)
            WHERE h.job_type = 'New Building' AND h.status_code = 5 AND h.hpdaffrdbl > 0
              AND m.x_2263 IS NOT NULL
            GROUP BY h.bbl""",
    }
    cells: dict[str, dict[str, list]] = {}
    counts = {}
    for kind, sql in kinds.items():
        pts = rows(con, sql)
        counts[kind] = len(pts)
        for pt in pts:
            if kind == "pipeline":
                pt["stage"] = metrics.STAGES[pt.pop("status_code")][0]
            key = f"{int(pt['x'] // NEAR_CELL_FT)}_{int(pt['y'] // NEAR_CELL_FT)}"
            cells.setdefault(key, {k: [] for k in kinds})[kind].append(pt)
    out = WEB_DATA / "near"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for key, c in cells.items():
        (out / f"{key}.json").write_text(json.dumps(c, separators=(",", ":")))
    size = sum(f.stat().st_size for f in out.iterdir())
    print(f"  nearby: {len(cells)} cells, {size / 1e6:.1f} MB, points {counts}")
    return {"cell_ft": NEAR_CELL_FT, "points": counts}


def main(argv: list[str]) -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    con = connect()
    print("Staging raw files…")
    stage_info = stage_all(con)
    for name, entry in stage_info["files"].items():
        print(f"  {name}: {entry['file']} ({entry['rows']:,} rows, pulled {entry['pulled_at']})")
    print(f"  lot → NTA: {stage_info['lot_nta_assignment']}")
    print(f"  wide-street rule: {stage_info['wide_streets']}")

    print("Computing metrics…")
    unmapped = metrics.run_all(con, RELEASES["housingdb"]["covers_through"])
    if unmapped:
        print(f"  ⚠ DOB NOW statuses not in the stage map (counted as under review): {unmapped}")
    n_recent, n_recent_nta = con.execute("SELECT count(*), count(nta2020) FROM recent").fetchone()
    print(f"  recent filings: {n_recent} jobs, {n_recent - n_recent_nta} without a neighborhood")
    zc = zoning_changes.zoning_change_tables(con, RELEASES["pluto"]["source_dates"]["zoning"])
    cs = one(con, """SELECT count(DISTINCT site_id) AS sites, count(*) AS lots, max(site_lots) AS largest,
                            (SELECT count(*) FROM lot_metrics WHERE in_used_site) AS underused_dropped
                     FROM combined_sites""")
    print(f"  ACRIS documents: {stage_info['acris_zoning']}")
    print(f"  combined zoning lots: {cs}")
    print(f"  rezonings (ZAP, map amendments in review or approved since {zoning_changes.REZONED_SINCE}): {zc}")
    con.execute(f"COPY (SELECT * FROM lot_metrics) TO '{PROCESSED / 'lot_metrics.parquet'}' (FORMAT parquet)")
    con.execute(f"COPY (SELECT * FROM hdb) TO '{PROCESSED / 'hdb.parquet'}' (FORMAT parquet)")

    max_year = con.execute("SELECT max(compltyear) FROM hdb WHERE status_code = 5").fetchone()[0]
    years = list(range(2010, max_year + 1))

    citywide = one(
        con,
        """SELECT
             (SELECT sum(classanet) FROM hdb WHERE status_code = 5 AND compltyear >= 2010) AS built_net,
             (SELECT sum(classanet) FROM hdb WHERE status_code BETWEEN 1 AND 4) AS pipeline_net,
             (SELECT sum(units) FROM recent) AS recent_net,
             (SELECT count(*) FROM recent) AS recent_jobs,
             (SELECT sum(built_area) / sum(allowed_std_area) FROM lot_metrics WHERE capacity_eligible) AS pct_built_std,
             (SELECT count(*) FROM lot_metrics WHERE underused_category IS NOT NULL) AS underused_lots""",
    )
    for k in ("lot_nta_assignment",):
        citywide[k] = stage_info[k]

    print("Writing web data…")
    if WEB_DATA.exists():
        shutil.rmtree(WEB_DATA)
    (WEB_DATA / "nta").mkdir(parents=True)

    index = rows(
        con,
        """SELECT n.nta2020 AS code, n.ntaname AS name, n.boroname AS borough,
                  n.ntatype <> '0' AS non_residential,
                  n.cdta2020 IN (SELECT unnest(?::VARCHAR[])) AS fast_track,
                  k.homes_2020,
                  coalesce(b.built, 0) AS built_net,
                  1000 * coalesce(b.built, 0) / nullif(k.homes_2020, 0) AS built_per_1000,
                  coalesce(p.pipeline, 0) AS pipeline_net,
                  coalesce(p.late, 0) AS pipeline_late,
                  coalesce(p.early, 0) AS pipeline_early,
                  1000 * coalesce(p.late, 0) / nullif(k.homes_2020, 0) AS pipeline_late_per_1000,
                  coalesce(r.recent, 0) AS recent_net,
                  c.pct_built_std, c.extra_aff_pct,
                  coalesce(u.lots, 0) AS underused_lots, coalesce(u.acres, 0) AS underused_acres
           FROM nta n
           LEFT JOIN (SELECT nta2020, sum(net) AS built FROM nta_built GROUP BY 1) b USING (nta2020)
           LEFT JOIN census_units k USING (nta2020)
           LEFT JOIN (SELECT nta2020, sum(net) AS pipeline,
                             sum(net) FILTER (WHERE status_code >= 3) AS late,
                             sum(net) FILTER (WHERE status_code <= 2) AS early
                      FROM nta_pipeline GROUP BY 1) p USING (nta2020)
           LEFT JOIN (SELECT nta2020, sum(net) AS recent FROM nta_recent GROUP BY 1) r USING (nta2020)
           LEFT JOIN nta_capacity c USING (nta2020)
           LEFT JOIN (SELECT nta2020, sum(lots) AS lots, sum(acres) AS acres FROM nta_underused GROUP BY 1) u USING (nta2020)
           ORDER BY n.boroname, n.ntaname""",
        [zoning_changes.FAST_TRACK["cdtas"]],
    )
    (WEB_DATA / "ntas.json").write_text(json.dumps(index, separators=(",", ":")))

    for n in index:
        payload = nta_payload(con, n["code"], years)
        (WEB_DATA / "nta" / f"{n['code']}.json").write_text(json.dumps(payload, separators=(",", ":")))

    nearby = write_nearby(con)
    _load_env()
    meta = {
        "built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "releases": RELEASES,
        "sources": {
            name: {k: e[k] for k in ("id", "title", "pulled_at", "rows")}
            for name, e in stage_info["files"].items()
        },
        "years": [years[0], years[-1]],
        "citywide": citywide,
        "underused_categories": metrics.UNDERUSED_CATEGORIES,
        # lot polygons on R2 (D11); null until R2_PUBLIC_URL is set, and the map falls back to dots
        "tiles": (
            {"url": tiles.tiles_url(), "min_zoom": tiles.MIN_ZOOM, "lots_url": tiles.lots_url(),
             "lot_bucket": tiles.LOT_BUCKET}
            if tiles.tiles_url() else None
        ),
        "nearby": nearby,
        "fast_track": zoning_changes.FAST_TRACK,
        "combined_lots": {"used_threshold": metrics.SITE_USED_THRESHOLD, **cs},
        "rezonings": {"since": zoning_changes.REZONED_SINCE, "project_url": zoning_changes.ZAP_PROJECT_URL, **zc},
    }
    (WEB_DATA / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"  {len(index)} neighborhoods → {WEB_DATA}")
    print(f"  citywide: {citywide}")


if __name__ == "__main__":
    main(sys.argv[1:])
