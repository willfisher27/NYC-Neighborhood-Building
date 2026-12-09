"""Zoning changes (methodology §6, decision D23): rezonings from ZAP and the Affordable Housing Fast Track.

Both explain why a lot's allowed floor area may differ from what PLUTO (and so §3) shows:
- a rezoning approved after PLUTO's zoning date isn't in our numbers yet;
- a rezoning in public review may change them;
- Fast Track districts get a shorter review for rezonings that add affordable housing.
"""

from __future__ import annotations

import duckdb

# Affordable Housing Fast Track (NYC Charter, amended Nov 2025). DCP named the 12 community districts
# with the lowest affordable housing production on 2026-10-01; in effect 2027-01-01 for five years,
# next list due Oct 2031. Checked 2026-12-09 against the Mayor's Office release, NBC New York,
# 6sqft and amNY (all agree).
FAST_TRACK = {
    "cdtas": ["BK10", "BK12", "BK18", "MN07", "MN08", "QN04", "QN05", "QN10", "QN11", "QN13", "SI02", "SI03"],
    "announced": "2026-10-01",
    "effective": "2027-01-01",
    "through": "2031-12-31",
    "source": "https://www.nyc.gov/mayors-office/news/2026/10/mamdani-administration-puts-12-neighborhoods-on-fast-track-for-a",
}

# Rezonings approved since this date are listed (with the ones still in review).
REZONED_SINCE = "2021-01-01"
ZAP_PROJECT_URL = "https://zap.planning.nyc.gov/projects/{}"


def stage_zap(con: duckdb.DuckDBPyConnection, projects_csv: str, bbl_csv: str) -> None:
    """ZAP projects with a zoning map amendment (action ZM) -> zap_projects, zap_lots."""
    con.execute(
        f"""
        CREATE OR REPLACE TABLE zap_projects AS
        WITH p AS (
            SELECT
                project_id, project_name AS name, left(project_brief, 400) AS brief,
                project_status, public_status, actions, applicant_type,
                try_cast(approval_date AS TIMESTAMP)::DATE AS approved,
                try_cast(certified_referred AS TIMESTAMP)::DATE AS certified,
                try_cast(app_filed_date AS TIMESTAMP)::DATE AS filed,
                coalesce(lower(mih_flag), '') = 'true' AS mih
            FROM read_csv('{projects_csv}', all_varchar = true)
            WHERE coalesce(actions, '') LIKE '%ZM%'
        )
        SELECT
            *,
            CASE
                WHEN approved IS NOT NULL
                     AND NOT regexp_matches(project_status, '^(Withdrawn|Terminated)') THEN 'approved'
                WHEN approved IS NULL AND project_status IN ('Active', 'On-Hold')
                     AND public_status = 'In Public Review' THEN 'in_review'
                WHEN approved IS NULL AND project_status IN ('Active', 'On-Hold')
                     AND public_status IN ('Filed', 'Noticed') THEN 'filed'
            END AS stage,
            applicant_type = 'DCP' AS city_plan
        FROM p
        """
    )
    con.execute(f"DELETE FROM zap_projects WHERE stage IS NULL OR (stage = 'approved' AND approved < DATE '{REZONED_SINCE}')")
    con.execute(
        f"""
        CREATE OR REPLACE TABLE zap_lots AS
        SELECT DISTINCT b.project_id, b.bbl
        FROM read_csv('{bbl_csv}', all_varchar = true) b
        JOIN zap_projects USING (project_id)
        WHERE length(b.bbl) = 10
        """
    )


def zoning_change_tables(con: duckdb.DuckDBPyConnection, pluto_zoning_date: str) -> dict:
    """-> nta_rezonings (one row per project × NTA), rezoning_lots (lot points for the nearby grid)."""
    con.execute(
        f"""
        CREATE OR REPLACE TABLE rezoning_lots AS
        SELECT z.project_id, z.bbl, l.nta2020, l.latitude, l.longitude,
               p.approved > DATE '{pluto_zoning_date}' AS after_pluto
        FROM zap_lots z
        JOIN zap_projects p USING (project_id)
        LEFT JOIN lots l USING (bbl)
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE nta_rezonings AS
        SELECT r.nta2020, p.project_id, p.name, p.brief, p.stage, p.approved, p.certified, p.filed,
               p.mih, p.city_plan, any_value(r.after_pluto) AS after_pluto, count(*) AS lots
        FROM rezoning_lots r JOIN zap_projects p USING (project_id)
        WHERE r.nta2020 IS NOT NULL
        GROUP BY ALL
        """
    )
    s = con.execute(
        """SELECT (SELECT count(*) FROM zap_projects),
                  (SELECT count(*) FROM zap_projects WHERE stage = 'approved'),
                  (SELECT count(*) FROM zap_lots),
                  (SELECT count(*) FROM rezoning_lots WHERE nta2020 IS NULL),
                  (SELECT count(*) FROM zap_projects p WHERE NOT EXISTS
                        (SELECT 1 FROM rezoning_lots r WHERE r.project_id = p.project_id AND r.nta2020 IS NOT NULL))"""
    ).fetchone()
    return dict(projects=s[0], approved=s[1], lots=s[2], lots_not_in_pluto=s[3], projects_without_lots=s[4])
