"""ZAP rezoning stages and lot/NTA assignment (methodology §6)."""

from __future__ import annotations

import csv

from nychousing.stage import connect
from nychousing.zoning_changes import FAST_TRACK, stage_zap, zoning_change_tables

PCOLS = ["project_id", "project_name", "project_brief", "project_status", "public_status", "actions",
         "applicant_type", "approval_date", "certified_referred", "app_filed_date", "mih_flag"]
PROJECTS = [
    # approved after PLUTO's zoning date -> approved, after_pluto
    ["P1", "Late Rezoning", "", "Active", "Completed", "ZM; ZR", "Private", "2026-10-06T00:00:00.000", "", "", "true"],
    # approved before -> approved, in our numbers
    ["P2", "Old Rezoning", "", "Complete", "Completed", "ZM", "DCP", "2023-05-01T00:00:00.000", "", "", "false"],
    # in public review
    ["P3", "Pending", "", "Active", "In Public Review", "ZM", "Private", "", "2026-06-15T00:00:00.000", "", ""],
    # filed only
    ["P4", "Filed", "", "On-Hold", "Filed", "ZM", "Private", "", "", "2024-01-01T00:00:00.000", ""],
    # approved before 2021 -> dropped
    ["P5", "Ancient", "", "Complete", "Completed", "ZM", "Private", "2019-01-01T00:00:00.000", "", "", ""],
    # no map amendment -> dropped
    ["P6", "Special permit", "", "Active", "In Public Review", "ZS", "Private", "", "2026-01-01T00:00:00.000", "", ""],
    # withdrawn after approval date -> dropped
    ["P7", "Withdrawn", "", "Withdrawn-Other", "Completed", "ZM", "Private", "2024-01-01T00:00:00.000", "", "", ""],
]
BCOLS = ["project_id", "bbl"]
BBLS = [["P1", "3000010001"], ["P1", "3000010002"], ["P2", "3000010001"], ["P3", "3000020001"],
        ["P4", "9999999999"], ["P5", "3000010001"], ["P6", "3000010001"], ["P3", ""]]


def _csv(path, cols, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
    return str(path)


def test_rezoning_stages_and_ntas(tmp_path):
    con = connect()
    con.execute("CREATE TABLE lots (bbl VARCHAR, nta2020 VARCHAR, latitude DOUBLE, longitude DOUBLE)")
    con.execute("INSERT INTO lots VALUES ('3000010001','X1',40.7,-73.9), ('3000010002','X2',40.7,-73.9), ('3000020001','X2',40.7,-73.9)")
    stage_zap(con, _csv(tmp_path / "p.csv", PCOLS, PROJECTS), _csv(tmp_path / "b.csv", BCOLS, BBLS))
    stages = dict(con.execute("SELECT project_id, stage FROM zap_projects ORDER BY 1").fetchall())
    assert stages == {"P1": "approved", "P2": "approved", "P3": "in_review", "P4": "filed"}
    stats = zoning_change_tables(con, "2026-09-30")
    assert stats["lots_not_in_pluto"] == 1  # P4's lot isn't in PLUTO
    assert stats["projects_without_lots"] == 1  # so P4 has no neighborhood
    rows = con.execute("SELECT nta2020, project_id, lots, after_pluto, mih, city_plan FROM nta_rezonings ORDER BY 1, 2").fetchall()
    assert rows == [
        ("X1", "P1", 1, True, True, False),
        ("X1", "P2", 1, False, False, True),
        ("X2", "P1", 1, True, True, False),
        ("X2", "P3", 1, None, False, False),
    ]


def test_fast_track_list():
    assert len(FAST_TRACK["cdtas"]) == 12 and len(set(FAST_TRACK["cdtas"])) == 12
