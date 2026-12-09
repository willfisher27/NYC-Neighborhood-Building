"""Build the lot PMTiles from MapPLUTO polygons + our lot metrics, and upload to R2.

Usage:
    python -m nychousing.tiles build    # data/processed/tiles/lots-<version>.pmtiles
    python -m nychousing.tiles upload   # to R2 (skips if that version is already there)
    python -m nychousing.tiles ensure   # upload only if R2 lacks this version (builds if needed)
    python -m nychousing.tiles check    # CI: warn (don't fail) if R2 lacks this version

Tiles stay lean (D11): only PLUTO-derived fields the map draws, so they change only with a
new PLUTO release (the filename carries the version). Weekly-changing things (underused lots,
which drop out when a new building is filed) are highlighted in the browser by BBL instead.
  bbl  10-char string
  h    1 = housing allowed (ResidFAR > 0, not PARK)
  p    % of allowed floor area built (integer), capacity-eligible lots only
  z    ZoneDist1
  n    2020 NTA code (so the map can show one neighborhood's lots)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .config import PROCESSED, RELEASES, REPO
from .download import _load_env
from .stage import connect, latest_raw

TILES_DIR = PROCESSED / "tiles"
MIN_ZOOM = 13  # below this, tippecanoe would have to drop lots; the map shows dots instead


# Bump when the tile fields change, so a new file name is used (old ones are cached as immutable).
TILES_SCHEMA = 2


def tiles_name() -> str:
    return f"lots-{RELEASES['pluto']['version']}-s{TILES_SCHEMA}.pmtiles"


def tiles_url() -> str | None:
    base = os.environ.get("R2_PUBLIC_URL", "").rstrip("/")
    return f"{base}/{tiles_name()}" if base else None


def build() -> Path:
    if not shutil.which("tippecanoe"):
        sys.exit("tippecanoe not found (brew install tippecanoe / apt install tippecanoe)")
    metrics = PROCESSED / "lot_metrics.parquet"
    if not metrics.exists():
        sys.exit("Run `make build` first (needs data/processed/lot_metrics.parquet)")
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
            "tippecanoe", "-o", str(out), "--force",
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


def upload(path: Path) -> None:
    s3, bucket = _r2()
    print(f"Uploading {path.name} to R2 bucket {bucket}…")
    s3.upload_file(
        str(path), bucket, path.name,
        # versioned filename (D11), so it can be cached forever
        ExtraArgs={"ContentType": "application/vnd.pmtiles", "CacheControl": "public, max-age=31536000, immutable"},
    )
    print(f"  done: {tiles_url()}")


def main(argv: list[str]) -> None:
    _load_env()
    cmd = argv[0] if argv else "build"
    path = TILES_DIR / tiles_name()
    if cmd == "build":
        build()
    elif cmd == "upload":
        upload(path if path.exists() else build())
    elif cmd == "ensure":
        if exists_on_r2(tiles_name()):
            print(f"{tiles_name()} already on R2; nothing to do.")
        else:
            upload(path if path.exists() else build())
    elif cmd == "check":
        if not os.environ.get("R2_ACCOUNT_ID"):
            print("::warning::R2 secrets not set; skipping lot tiles check")
        elif exists_on_r2(tiles_name()):
            print(f"{tiles_url()} is on R2.")
        else:
            print(f"::warning::{tiles_name()} is not on R2. Run `make tiles` locally; the map shows dots only until then.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
