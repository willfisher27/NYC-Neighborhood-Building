"""Download raw datasets from NYC Open Data into data/raw/.

Usage:
    python -m nychousing.download            # all datasets
    python -m nychousing.download pluto nta  # specific ones
    python -m nychousing.download --missing  # only datasets not in the manifest yet
    python -m nychousing.download --prune    # CI: delete all but the newest raw file per dataset
    python -m nychousing.download --refresh-mirror  # pull mirrored datasets (ACRIS) and upload to R2

Raw files are immutable: each pull writes a new dated file and appends an entry
(dataset, file, pull time, row count) to data/raw/manifest.json.
"""

from __future__ import annotations

import csv
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import io
import json
import os
import ssl
import sys
import time
import urllib.parse
import urllib.request

from .config import DATASETS, MANIFEST, RAW, REPO, SOCRATA_BASE

PAGE = 50_000

try:  # python.org builds on macOS ship without a CA bundle
    import certifi

    _SSL = ssl.create_default_context(cafile=certifi.where())
except ImportError:  # pragma: no cover
    _SSL = ssl.create_default_context()


def _load_env() -> None:
    env = REPO / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def _get(url: str, retries: int = 4, max_wait: int = 15) -> bytes:
    headers = {"User-Agent": "nyc-housing-near-you-pipeline"}
    token = os.environ.get("SOCRATA_APP_TOKEN")
    if token:
        headers["X-App-Token"] = token
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=300, context=_SSL) as r:
                return r.read()
        except Exception as e:  # network hiccups / 5xx from Socrata
            if attempt == retries - 1:
                raise
            wait = min(5 * 2**attempt, max_wait)
            print(f"  retry in {wait}s after error: {e}", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def _columns(ds: dict) -> list[str] | None:
    if ds.get("select"):
        return ds["select"]
    if ds.get("exclude"):
        meta = json.loads(_get(f"{SOCRATA_BASE}/api/views/{ds['id']}.json"))
        return [
            c["fieldName"]
            for c in meta["columns"]
            if not c["fieldName"].startswith(":") and c["fieldName"] not in ds["exclude"]
        ]
    return None


def fetch_csv(ds: dict, out_path) -> int:
    cols = _columns(ds)
    rows = 0
    offset = 0
    with open(out_path, "w", newline="") as f:
        writer = None
        while True:
            params = {"$limit": PAGE, "$offset": offset, "$order": ":id"}
            if cols:
                params["$select"] = ",".join(cols)
            if ds.get("where"):
                params["$where"] = ds["where"]
            url = f"{SOCRATA_BASE}/resource/{ds['id']}.csv?" + urllib.parse.urlencode(params)
            reader = csv.reader(io.StringIO(_get(url).decode("utf-8")))
            header = next(reader, None)
            page = list(reader)
            if writer is None:
                writer = csv.writer(f)
                writer.writerow(header)
            writer.writerows(page)
            rows += len(page)
            print(f"  {ds['id']}: {rows:,} rows")
            if len(page) < PAGE:
                break
            offset += PAGE
    return rows


def fetch_geojson(ds: dict, out_path) -> int:
    url = f"{SOCRATA_BASE}/resource/{ds['id']}.geojson?$limit=100000"
    body = _get(url)
    n = len(json.loads(body)["features"])
    out_path.write_bytes(body)
    return n


def fetch_url(ds: dict, out_path) -> int:
    """Plain file download (streamed). Returns size in bytes."""
    req = urllib.request.Request(ds["url"], headers={"User-Agent": "nyc-housing-near-you-pipeline"})
    size = 0
    with urllib.request.urlopen(req, timeout=600, context=_SSL) as r, open(out_path, "wb") as f:
        expected = int(r.headers.get("Content-Length") or 0)
        while chunk := r.read(1 << 20):
            f.write(chunk)
            size += len(chunk)
    if expected and size != expected:
        raise RuntimeError(f"{ds['id']}: got {size} bytes, expected {expected}")
    return size


def fetch_acris_zoning(ds: dict, out_path) -> int:
    """ACRIS documents of the given types joined to the lots they cover (O12 / D24).

    Master (`ds['id']`) filtered by doc_type, then Legals (`ds['legals_id']`) fetched in batches of
    document IDs. One CSV row per document x lot. Checks every document got at least one lot row
    count back from the API for its batch.
    """
    types = ",".join(f"'{t}'" for t in ds["doc_types"])
    params = {"$select": "document_id,doc_type,document_date,recorded_datetime",
              "$where": f"doc_type in ({types})", "$limit": 500_000}
    docs = json.loads(_get(f"{SOCRATA_BASE}/resource/{ds['id']}.json?" + urllib.parse.urlencode(params)))
    expected_docs = int(json.loads(_get(
        f"{SOCRATA_BASE}/resource/{ds['id']}.json?" + urllib.parse.urlencode(
            {"$select": "count(*)", "$where": f"doc_type in ({types})"})))[0]["count"])
    if len(docs) != expected_docs:
        raise RuntimeError(f"{ds['id']}: got {len(docs)} documents, API reports {expected_docs}")
    by_id = {d["document_id"]: d for d in docs}
    ids = list(by_id)
    cols = ["document_id", "doc_type", "document_date", "recorded_datetime",
            "borough", "block", "lot", "air_rights", "partial_lot"]
    def legals(batch: list[str]) -> list[dict]:
        # 300 IDs keeps the URL under Socrata's limit (414 beyond ~1000)
        where = "document_id in (" + ",".join(f"'{x}'" for x in batch) + ")"
        legal_params = {"$select": "document_id,borough,block,lot,air_rights,partial_lot",
                        "$where": where, "$limit": 50_000}
        # Socrata throttles bursts from CI runners (503s, timeouts): be patient per batch
        return json.loads(_get(f"{SOCRATA_BASE}/resource/{ds['legals_id']}.json?"
                               + urllib.parse.urlencode(legal_params), retries=8, max_wait=60))

    batches = [ids[i:i + 300] for i in range(0, len(ids), 300)]
    rows = 0
    # ~9 s per batch from Socrata; 4 at a time brings ~160 batches from ~24 min to ~7 min
    with open(out_path, "w", newline="") as f, ThreadPoolExecutor(4) as pool:
        w = csv.writer(f)
        w.writerow(cols)
        for result in pool.map(legals, batches):
            for r in result:
                d = by_id[r["document_id"]]
                w.writerow([d.get(c) if c in d else r.get(c) for c in cols])
                rows += 1
    print(f"  {len(docs):,} documents")
    return rows


def _expected_count(ds: dict) -> int:
    params = {"$select": "count(*)"}
    if ds.get("where"):
        params["$where"] = ds["where"]
    url = f"{SOCRATA_BASE}/resource/{ds['id']}.json?" + urllib.parse.urlencode(params)
    return int(json.loads(_get(url))[0]["count"])


def download(name: str, from_source: bool = False) -> dict:
    ds = DATASETS[name]
    now = dt.datetime.now(dt.timezone.utc)
    folder = RAW / name
    folder.mkdir(parents=True, exist_ok=True)
    ext = ds.get("ext") or ("geojson" if ds["format"] == "geojson" else "csv")
    out = folder / f"{name}_{now:%Y-%m-%d}.{ext}"
    print(f"{name} ({ds['id']}) -> {out.relative_to(REPO)}")
    tmp = out.with_suffix(out.suffix + ".part")
    mirror_base = os.environ.get("R2_PUBLIC_URL", "").rstrip("/")
    if ds.get("mirror") and mirror_base and not from_source:
        # copy on R2 (see config); rows counted from the file
        fetch_url({**ds, "url": f"{mirror_base}/{ds['mirror']}"}, tmp)
        with open(tmp, newline="") as f:
            rows = sum(1 for _ in csv.reader(f)) - 1
        print(f"  from the R2 mirror ({ds['mirror']})")
    elif ds["format"] == "url":
        rows = fetch_url(ds, tmp)  # bytes, checked against Content-Length
    elif ds["format"] == "acris_zoning":
        rows = fetch_acris_zoning(ds, tmp)  # document count checked inside
    else:
        rows = fetch_geojson(ds, tmp) if ds["format"] == "geojson" else fetch_csv(ds, tmp)
        expected = _expected_count(ds)
        if rows != expected:
            tmp.unlink()
            raise RuntimeError(f"{name}: got {rows} rows, API reports {expected}")
    tmp.replace(out)
    entry = {
        "dataset": name,
        "id": ds["id"],
        "title": ds["title"],
        "file": str(out.relative_to(REPO)),
        "pulled_at": now.isoformat(timespec="seconds"),
        "rows": rows,
    }
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else []
    manifest.append(entry)
    MANIFEST.write_text(json.dumps(manifest, indent=2))
    print(f"  done: {rows:,} rows")
    return entry


def prune() -> None:
    """CI only: delete raw files that aren't the newest for their dataset, so the restored cache
    doesn't grow week over week. The manifest keeps its history."""
    entries = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else []
    keep = {REPO / e["file"] for e in {e["dataset"]: e for e in entries}.values()}
    freed = 0
    for f in RAW.glob("*/*"):
        if f.is_file() and f not in keep:
            freed += f.stat().st_size
            f.unlink()
    print(f"pruned old raw files: {freed / 1e6:.0f} MB")


def refresh_mirror(name: str) -> None:
    """Pull a mirrored dataset from its source and upload it to R2 (monthly workflow / `make acris`)."""
    from .tiles import _r2  # boto3 only needed here

    entry = download(name, from_source=True)
    s3, bucket = _r2()
    s3.upload_file(str(REPO / entry["file"]), bucket, DATASETS[name]["mirror"],
                   ExtraArgs={"ContentType": "text/csv", "CacheControl": "public, max-age=3600"})
    print(f"  uploaded to R2: {DATASETS[name]['mirror']} ({entry['rows']:,} rows)")


def main(argv: list[str]) -> None:
    _load_env()
    if argv == ["--prune"]:
        prune()
        return
    if argv[:1] == ["--refresh-mirror"]:
        for n in argv[1:] or [n for n in DATASETS if DATASETS[n].get("mirror")]:
            refresh_mirror(n)
        return
    if "--missing" in argv:
        # only datasets with no raw file yet (e.g. a new dataset on top of a cached data/raw)
        have = {e["dataset"] for e in json.loads(MANIFEST.read_text())} if MANIFEST.exists() else set()
        wanted = [a for a in argv if a != "--missing"]
        argv = [n for n in (wanted or DATASETS) if n not in have and (wanted or not DATASETS[n].get("on_demand"))]
        if not argv:
            print("All datasets already downloaded.")
            return
    names = argv or [n for n in DATASETS if not DATASETS[n].get("on_demand")]
    unknown = [n for n in names if n not in DATASETS]
    if unknown:
        sys.exit(f"Unknown dataset(s): {unknown}. Choose from {list(DATASETS)}")
    have = {e["dataset"] for e in json.loads(MANIFEST.read_text())} if MANIFEST.exists() else set()
    for n in names:
        try:
            download(n)
        except Exception as e:
            # Keep the previous raw file (from the cache) rather than fail the whole refresh; the
            # site shows each source's pull date, so a stale source stays visible.
            if n not in have:
                raise
            for part in (RAW / n).glob("*.part"):
                part.unlink()
            print(f"::warning::{n}: download failed ({e}); keeping the previous raw file")


if __name__ == "__main__":
    main(sys.argv[1:])
