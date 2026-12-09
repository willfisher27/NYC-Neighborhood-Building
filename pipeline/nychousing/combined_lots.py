"""Combined zoning lots and development-rights transfers from ACRIS (methodology §3/§4, decision D24).

Zoning applies to the zoning lot, which can be several tax lots; floor area can also be moved between
lots. PLUTO (and §3) work per tax lot, so a building using a neighbor's floor area looks over its limit
and the neighbor looks underused. ACRIS records:
- ZONE: zoning lot description (lists every tax lot in the zoning lot; filed with new buildings, too)
- DEVR / AIRRIGHT: development-rights / air-rights transfers between lots

-> table combined_sites (bbl, site_id, site_lots, site_built, site_allowed, site_pct, recorded, doc_types,
   members); lot_metrics.underused_category is cleared for lots whose site already used most of its room.
"""

from __future__ import annotations

import duckdb

# §4: an underused candidate in a combined site is dropped when the site has built at least this
# share of its allowed floor area (the room has been used next door).
SITE_USED_THRESHOLD = 0.75


def stage_acris_zoning(con: duckdb.DuckDBPyConnection, path: str) -> dict:
    """ACRIS document x lot rows -> acris_zl (document_id, doc_type, recorded, bbl), BBLs matched to PLUTO."""
    con.execute(
        f"""
        CREATE OR REPLACE TABLE acris_raw AS
        SELECT DISTINCT
            document_id, doc_type,
            coalesce(try_cast(recorded_datetime AS TIMESTAMP), try_cast(document_date AS TIMESTAMP))::DATE AS recorded,
            borough || lpad(block, 5, '0') || lpad(lot, 4, '0') AS raw_bbl,
            try_cast(lot AS INTEGER) AS lot_no
        FROM read_csv('{path}', all_varchar = true)
        WHERE borough BETWEEN '1' AND '5' AND try_cast(block AS INTEGER) > 0 AND try_cast(lot AS INTEGER) > 0
        """
    )
    # Condo unit lots (1001-6999 in ACRIS) aren't in PLUTO: use the block's billing lot (7501+) when the
    # block has exactly one.
    con.execute(
        """
        CREATE OR REPLACE TABLE acris_zl AS
        WITH billing AS (
            SELECT left(bbl, 6) AS boro_block, min(bbl) AS bbl
            FROM lots WHERE right(bbl, 4)::INTEGER >= 7501
            GROUP BY 1 HAVING count(*) = 1
        )
        SELECT a.document_id, a.doc_type, a.recorded, a.raw_bbl,
               coalesce(l.bbl, CASE WHEN a.lot_no BETWEEN 1001 AND 6999 THEN b.bbl END) AS bbl
        FROM acris_raw a
        LEFT JOIN lots l ON l.bbl = a.raw_bbl
        LEFT JOIN billing b ON b.boro_block = left(a.raw_bbl, 6)
        """
    )
    s = con.execute(
        """SELECT count(DISTINCT document_id), count(*), count(bbl),
                  count(*) FILTER (WHERE bbl IS NOT NULL AND bbl <> raw_bbl)
           FROM acris_zl"""
    ).fetchone()
    return dict(documents=s[0], document_lots=s[1], matched=s[2], via_condo_billing_lot=s[3])


def combined_sites(con: duckdb.DuckDBPyConnection) -> dict:
    """Group lots into combined sites (needs acris_zl and lot_metrics)."""
    # Links: ZONE documents that are each listed lot's most recent ZONE document (later descriptions
    # replace earlier ones), and every DEVR / AIRRIGHT transfer. Only documents covering 2+ PLUTO lots.
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE zl_docs AS
        WITH z AS (SELECT DISTINCT document_id, doc_type, recorded, bbl FROM acris_zl WHERE bbl IS NOT NULL),
        latest_zone AS (
            SELECT bbl, arg_max(document_id, (recorded, document_id)) AS document_id
            FROM z WHERE doc_type = 'ZONE' GROUP BY bbl
        ),
        doc AS (
            SELECT document_id, any_value(doc_type) AS doc_type, max(recorded) AS recorded,
                   list(DISTINCT bbl ORDER BY bbl) AS bbls
            FROM z GROUP BY document_id HAVING count(DISTINCT bbl) >= 2
        )
        SELECT d.* FROM doc d
        WHERE d.doc_type <> 'ZONE'
           OR NOT EXISTS (  -- every listed lot's latest ZONE doc is this one
                SELECT 1 FROM unnest(d.bbls) AS u(b) JOIN latest_zone lz ON lz.bbl = u.b
                WHERE lz.document_id <> d.document_id)
        """
    )
    docs = con.execute("SELECT document_id, doc_type, recorded, bbls FROM zl_docs").fetchall()

    # union-find over lots
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for _, _, _, bbls in docs:
        root = find(bbls[0])
        for b in bbls[1:]:
            r = find(b)
            if r != root:
                parent[max(r, root)] = min(r, root)
                root = min(r, root)
    lot_site = [(b, find(b)) for b in parent]
    con.execute("CREATE OR REPLACE TEMP TABLE lot_site (bbl VARCHAR, root VARCHAR)")
    if lot_site:
        con.executemany("INSERT INTO lot_site VALUES (?, ?)", lot_site)
    con.execute("CREATE OR REPLACE TEMP TABLE doc_rows (document_id VARCHAR, doc_type VARCHAR, recorded DATE, bbl VARCHAR)")
    flat = [(d, t, r, b) for d, t, r, bbls in docs for b in bbls]
    if flat:
        con.executemany("INSERT INTO doc_rows VALUES (?, ?, ?, ?)", flat)

    con.execute(
        """
        CREATE OR REPLACE TABLE combined_sites AS
        WITH site AS (
            SELECT s.root,
                   min(s.bbl) AS site_id,
                   count(*) AS site_lots,
                   sum(m.built_area) FILTER (WHERE m.capacity_eligible) AS site_built,
                   sum(m.allowed_std_area) FILTER (WHERE m.capacity_eligible) AS site_allowed,
                   list(s.bbl ORDER BY s.bbl) AS members
            FROM lot_site s JOIN lot_metrics m USING (bbl)
            GROUP BY s.root HAVING count(*) >= 2
        ),
        site_docs AS (
            SELECT s.root, max(d.recorded) AS recorded, list(DISTINCT d.doc_type ORDER BY d.doc_type) AS doc_types
            FROM lot_site s JOIN doc_rows d USING (bbl) GROUP BY s.root
        )
        SELECT s.bbl, site.site_id, site.site_lots, site.site_built, site.site_allowed,
               site.site_built / nullif(site.site_allowed, 0) AS site_pct,
               sd.recorded, sd.doc_types, site.members
        FROM lot_site s JOIN site USING (root) LEFT JOIN site_docs sd USING (root)
        """
    )
    # §4: drop underused candidates whose combined site already used most of its room
    con.execute(
        f"""
        CREATE OR REPLACE TABLE lot_metrics AS
        SELECT m.* EXCLUDE (underused_category),
               (m.underused_category IS NOT NULL AND c.site_pct >= {SITE_USED_THRESHOLD}) AS in_used_site,
               CASE WHEN c.site_pct >= {SITE_USED_THRESHOLD} THEN NULL ELSE m.underused_category END AS underused_category
        FROM lot_metrics m LEFT JOIN combined_sites c USING (bbl)
        """
    )
    s = con.execute(
        """SELECT (SELECT count(*) FROM zl_docs), count(DISTINCT site_id), count(*), max(site_lots),
                  (SELECT count(*) FROM lot_metrics WHERE in_used_site)
           FROM combined_sites"""
    ).fetchone()
    return dict(linking_documents=s[0], sites=s[1], lots=s[2], largest_site=s[3], underused_dropped=s[4])
