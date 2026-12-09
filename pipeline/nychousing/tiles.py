"""Static lot assets on R2 (D11, D21): lot PMTiles + per-block lot detail files.

Usage:
    python -m nychousing.tiles build    # build both into data/processed/tiles/
    python -m nychousing.tiles upload   # build if needed, upload both to R2
    python -m nychousing.tiles ensure   # upload only what R2 lacks for this version
    python -m nychousing.tiles check    # CI: warn (don't fail) if R2 lacks this version

Both depend only on PLUTO (+ our capacity formulas), so they change only with a new PLUTO
release or a methodology change. The version (PLUTO release + LOTS_SCHEMA) is in every name and
files are cached as immutable. Weekly-changing things (underused lots, which drop out when a new
building is filed; nearby projects) come from the site's own JSON instead.

Tiles (layer "lots"), only fields the map draws:
  bbl  10-char string
  h    1 = housing allowed (ResidFAR > 0, not PARK)
  p    % of allowed floor area built (integer), capacity-eligible lots only
  z    ZoneDist1
  n    2020 NTA code (so the map can show one neighborhood's lots)

Lot details (address lookup, methodology.md §5): lots-<version>/<key>.json, gzip-encoded,
key = borough digit + (block // LOT_BUCKET), e.g. BBL 3025380001 -> "3126".
Format: {"c": [column names], "r": {"<bbl>": [values in column order]}}.
"""

from __future__ import annotations

import gzip
import json
import math
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .config import PROCESSED, RELEASES, REPO
from .download import _load_env
from .stage import connect, latest_raw

TILES_DIR = PROCESSED / "tiles"
MIN_ZOOM = 13  # below this, tippecanoe would have to drop lots; the map shows dots instead
LOT_BUCKET = 20  # tax blocks per lot-detail file (~1,900 files, ~25 KB gzipped each)

# Bump when tile fields, lot-detail fields or capacity formulas change, so new names are used
# (old ones are cached as immutable).
LOTS_SCHEMA = 5

LOT_COLUMNS = [
    "address", "nta2020", "landuse", "bldgclass", "ownertype",
    "zonedist1", "zonedist2", "zonedist3", "zonedist4", "overlay1", "overlay2",
    "spdist1", "spdist2", "spdist3", "ltdheight", "splitzone", "transitzone",
    "mih_opt1", "mih_opt2", "mih_opt3", "mih_opt4",
    "lotarea", "bldgarea", "resarea", "comarea", "numfloors", "unitsres", "yearbuilt",
    "builtfar", "residfar", "affresfar", "std_far", "wide_rule", "wide_frac",
    "built_area", "allowed_std_area", "allowed_aff_area", "pct_built_std",
    "housing_allowed", "capacity_eligible", "capacity_excluded_use", "is_nycha", "area_unknown",
    "flag_landmark", "flag_histdist", "flag_edesig", "flag_city_owned", "flag_area_estimated",
    "flag_ltdheight", "flag_splitzone",
    "latitude", "longitude", "x_2263", "y_2263",
]


def version() -> str:
    return f"{RELEASES['pluto']['version']}-s{LOTS_SCHEMA}"


def tiles_name() -> str:
    return f"lots-{version()}.pmtiles"


def lots_prefix() -> str:
    return f"lots-{version()}"


def _base() -> str:
    return os.environ.get("R2_PUBLIC_URL", "").rstrip("/")


def tiles_url() -> str | None:
    return f"{_base()}/{tiles_name()}" if _base() else None


def lots_url() -> str | None:
    return f"{_base()}/{lots_prefix()}/" if _base() else None


def lot_key(bbl: str) -> str:
    return f"{bbl[0]}{int(bbl[1:6]) // LOT_BUCKET}"


def _metrics_path() -> Path:
    path = PROCESSED / "lot_metrics.parquet"
    if not path.exists():
        sys.exit("Run `make build` first (needs data/processed/lot_metrics.parquet)")
    return path


def build_tiles() -> Path:
    if not shutil.which("tippecanoe"):
        sys.exit("tippecanoe not found (brew install tippecanoe / apt install tippecanoe)")
    metrics = _metrics_path()
    zip_path = REPO / latest_raw("mappluto")["file"]
    TILES_DIR.mkdir(parents=True, exist_ok=True)
    seq = TILES_DIR / "lots.geojsonl"
    out = TILES_DIR / tiles_name()

    con = connect()
    print("Joining MapPLUTO polygons to lot metrics…")
    con.execute(
        f"""
        CREATE TABLE tile_lots AS
        SELECT
            lpad(CAST(CAST(p.BBL AS BIGINT) AS VARCHAR), 10, '0') AS bbl,
            CASE WHEN m.housing_allowed THEN 1 ELSE 0 END AS h,
            CASE WHEN m.capacity_eligible THEN CAST(round(100 * m.pct_built_std) AS INTEGER) END AS p,
            m.zonedist1 AS z,
            m.nta2020 AS n,
            ST_Transform(p.geom, 'EPSG:2263', 'EPSG:4326') AS geom
        FROM ST_Read('/vsizip/{zip_path}/MapPLUTO.shp') p
        LEFT JOIN '{metrics}' m ON m.bbl = lpad(CAST(CAST(p.BBL AS BIGINT) AS VARCHAR), 10, '0')
        """
    )
    n, unmatched = con.execute("SELECT count(*), count(*) FILTER (WHERE z IS NULL AND h = 0) FROM tile_lots").fetchone()
    print(f"  {n:,} polygons ({unmatched:,} without a PLUTO match)")
    if seq.exists():
        seq.unlink()
    con.execute(f"COPY tile_lots TO '{seq}' WITH (FORMAT GDAL, DRIVER 'GeoJSONSeq')")

    print("Running tippecanoe…")
    subprocess.run(
        [
            "tippecanoe", "-o", str(out), "--force", "--quiet",
            "-l", "lots", "-n", f"NYC tax lots (MapPLUTO {RELEASES['pluto']['version']})",
            "-Z", str(MIN_ZOOM), "-z", "15",
            "--drop-smallest-as-needed", "--simplification=4",
            "--no-tile-stats", "-P", str(seq),
        ],
        check=True,
    )
    seq.unlink()
    print(f"  {out.relative_to(REPO)}: {out.stat().st_size / 1e6:.0f} MB")
    return out


def _compact(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, float):
        if math.isnan(v):
            return None
        return round(v, 6) if abs(v) < 1000 else round(v)
    return v


def build_lot_files() -> Path:
    import duckdb

    out = TILES_DIR / lots_prefix()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    rows = duckdb.sql(f"SELECT bbl, {', '.join(LOT_COLUMNS)} FROM '{_metrics_path()}'").fetchall()
    files: dict[str, dict] = {}
    for r in rows:
        bbl = r[0]
        files.setdefault(lot_key(bbl), {})[bbl] = [_compact(v) for v in r[1:]]
    for key, recs in files.items():
        body = json.dumps({"c": LOT_COLUMNS, "r": recs}, separators=(",", ":")).encode()
        (out / f"{key}.json").write_bytes(gzip.compress(body, mtime=0))
    size = sum(f.stat().st_size for f in out.iterdir())
    print(f"  {out.relative_to(REPO)}/: {len(files):,} files, {len(rows):,} lots, {size / 1e6:.0f} MB gzipped")
    return out


def _r2():
    _load_env()
    try:
        import boto3
    except ImportError:
        sys.exit("pip install boto3")
    acct = os.environ.get("R2_ACCOUNT_ID")
    if not acct:
        sys.exit("R2_ACCOUNT_ID not set (.env or GitHub secret)")
    s3 = boto3.client(
        "s3",
        endpoint_url=f"https://{acct}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )
    return s3, os.environ["R2_BUCKET"]


def exists_on_r2(name: str) -> bool:
    s3, bucket = _r2()
    try:
        s3.head_object(Bucket=bucket, Key=name)
        return True
    except s3.exceptions.ClientError as e:
        if e.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
            return False
        raise


IMMUTABLE = "public, max-age=31536000, immutable"  # versioned names (D11)
DONE_MARKER = "_complete"  # written last, so a half-finished upload doesn't count


def upload_tiles(path: Path) -> None:
    s3, bucket = _r2()
    print(f"Uploading {path.name} to R2 bucket {bucket}…")
    s3.upload_file(str(path), bucket, path.name,
                   ExtraArgs={"ContentType": "application/vnd.pmtiles", "CacheControl": IMMUTABLE})
    print(f"  done: {tiles_url()}")


def upload_lot_files(folder: Path) -> None:
    s3, bucket = _r2()
    files = sorted(folder.glob("*.json"))
    print(f"Uploading {len(files):,} lot files to R2 {bucket}/{folder.name}/…")

    def put(f: Path) -> None:
        s3.put_object(Bucket=bucket, Key=f"{folder.name}/{f.name}", Body=f.read_bytes(),
                      ContentType="application/json", ContentEncoding="gzip", CacheControl=IMMUTABLE)

    with ThreadPoolExecutor(16) as pool:
        list(pool.map(put, files))
    s3.put_object(Bucket=bucket, Key=f"{folder.name}/{DONE_MARKER}", Body=str(len(files)).encode())
    print(f"  done: {lots_url()}")


def main(argv: list[str]) -> None:
    _load_env()
    cmd = argv[0] if argv else "build"
    tiles_path = TILES_DIR / tiles_name()
    lots_path = TILES_DIR / lots_prefix()
    if cmd == "build":
        build_tiles()
        build_lot_files()
    elif cmd in ("upload", "ensure"):
        force = cmd == "upload"
        if force or not exists_on_r2(tiles_name()):
            upload_tiles(tiles_path if tiles_path.exists() else build_tiles())
        else:
            print(f"{tiles_name()} already on R2.")
        if force or not exists_on_r2(f"{lots_prefix()}/{DONE_MARKER}"):
            upload_lot_files(lots_path if lots_path.exists() else build_lot_files())
        else:
            print(f"{lots_prefix()}/ already on R2.")
    elif cmd == "check":
        if not os.environ.get("R2_ACCOUNT_ID"):
            print("::warning::R2 secrets not set; skipping lot assets check")
            return
        missing = [n for n in (tiles_name(), f"{lots_prefix()}/{DONE_MARKER}") if not exists_on_r2(n)]
        if missing:
            print(f"::warning::Not on R2: {missing}. Run `make tiles` locally; until then the lot map and "
                  "address lookup lot details won't load.")
        else:
            print(f"{tiles_url()} and {lots_url()} are on R2.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
