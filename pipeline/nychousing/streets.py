"""Wide-street adjustment for allowed residential floor area (methodology §3, decision D22).

In R6, R7-1, R7-2 and R8 (and commercial / mixed districts that use them as their residential
equivalent), PLUTO's ResidFAR is the height-factor maximum. Zoning also allows Quality Housing
buildings, whose maximum depends on the street (ZR 23-22): more floor area "for zoning lots, or
portions thereof, located within 100 feet of a wide street". A wide street is 75 ft or more
(ZR 12-10).

This module measures, for each affected lot, the share of its area within 100 ft of a wide
street's street line -> table lot_wide (bbl, wide_frac). metrics.lot_metrics() turns that into
an adjusted standard FAR.
"""

from __future__ import annotations

import duckdb

# ResidFAR value PLUTO gives the district -> (Quality Housing narrow-street FAR, wide-street FAR),
# from ZR 23-22 as amended 12/5/2024 (City of Yes).
QH_FAR = {
    2.43: (2.20, 3.00),  # R6
    3.44: (3.44, 4.00),  # R7-1, R7-2
    6.02: (6.02, 7.20),  # R8
}
WIDE_STREET_FT = 75
WIDE_REACH_FT = 100

# Roadway types that are not a street a lot can front.
_NOT_FRONTAGE = ("Bridge", "Viadct", "Subsurfc", "Walkway", "Step_Stair_ST", "Boardwalk")


def residential_part(col: str) -> str:
    """SQL: the residential district of a zone code ('M1-2/R6' -> 'R6', 'C4-3' -> 'C4-3')."""
    return f"split_part(coalesce({col}, ''), '/', -1)"


def wide_street_eligible(zonedist: str = "zonedist1", residfar: str = "residfar") -> str:
    """SQL predicate: lot is in a non-contextual district where the wide-street rule applies.

    Keyed on PLUTO's ResidFAR (2.43 / 3.44 / 6.02 identify the R6 / R7-1,R7-2 / R8 rules, including
    their commercial equivalents like C4-3 or C6-2). Contextual districts (letter suffix A, B, D,
    F or X: R8A, C6-2A, C4-4D ...) have one FAR whatever the street, so they are left out.
    """
    fars = ", ".join(str(f) for f in QH_FAR)
    return (
        f"(round({residfar}, 2) IN ({fars}) "
        f"AND NOT regexp_matches({residential_part(zonedist)}, '[ABDFX]$'))"
    )


def stage_wide_streets(con: duckdb.DuckDBPyConnection, streets_path: str, mappluto_zip: str) -> dict:
    """Build table lot_wide(bbl, wide_frac) for lots in `lots` that the rule can apply to."""
    # Mapped width is text: '60', '>75', '~80', 'Unknown but <75', '60-75'. Take the smallest
    # number; '<' or no number -> not wide (we only raise the limit when the map says so).
    con.execute(
        rf"""
        CREATE OR REPLACE TEMP TABLE wide_zone AS
        WITH s AS (
            SELECT
                streetwidt AS width_text,
                list_min(list_transform(regexp_extract_all(streetwidt, '\d+(?:\.\d+)?'),
                                        lambda x: x::DOUBLE)) AS width_ft,
                ST_Transform(geom, 'EPSG:4326', 'EPSG:2263') AS g
            FROM ST_Read('{streets_path}')
            WHERE feat_type = 'Mapped_St'
              AND coalesce(roadway_typ, '') NOT IN {_NOT_FRONTAGE}
        )
        -- centerline + half the width = street line; + 100 ft = the wide-street reach
        SELECT ST_Buffer(g, width_ft / 2 + {WIDE_REACH_FT}) AS zone
        FROM s
        WHERE width_ft >= {WIDE_STREET_FT} AND NOT coalesce(width_text, '') LIKE '%<%'
        """
    )
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE wide_lot_geom AS
        SELECT lpad(CAST(CAST(BBL AS BIGINT) AS VARCHAR), 10, '0') AS bbl, ST_Union_Agg(geom) AS g
        FROM ST_Read('/vsizip/{mappluto_zip}/MapPLUTO.shp')
        WHERE lpad(CAST(CAST(BBL AS BIGINT) AS VARCHAR), 10, '0') IN (
            SELECT bbl FROM lots WHERE {wide_street_eligible()}
        )
        GROUP BY 1
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE lot_wide AS
        SELECT
            l.bbl,
            CASE WHEN ST_Area(l.g) > 0
                 THEN least(coalesce(ST_Area(ST_Intersection(l.g, ST_Union_Agg(w.zone))), 0)
                            / ST_Area(l.g), 1)
                 ELSE 0 END AS wide_frac
        FROM wide_lot_geom l
        LEFT JOIN wide_zone w ON ST_Intersects(l.g, w.zone)
        GROUP BY l.bbl, l.g
        """
    )
    stats = con.execute(
        """
        SELECT
            (SELECT count(*) FROM wide_zone),
            count(*),
            count(*) FILTER (WHERE wide_frac > 0),
            count(*) FILTER (WHERE wide_frac >= 0.999)
        FROM lot_wide
        """
    ).fetchone()
    return dict(wide_segments=stats[0], lots=stats[1], lots_touching_wide=stats[2], lots_all_wide=stats[3])
