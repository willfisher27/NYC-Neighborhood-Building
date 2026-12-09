# NYC Housing Near You

A free public dashboard showing how housing is changing in each NYC neighborhood: homes built since 2010, what's coming, how much of the floor area zoning allows has been built, and underused lots where housing is allowed.

Built entirely from NYC Open Data. Method: [`docs/methodology.md`](docs/methodology.md). Sources: [`docs/data-sources.md`](docs/data-sources.md). Decisions: [`docs/decisions.md`](docs/decisions.md).

## Quick start

Requires Python 3.12+ and Node 22+.

```sh
make install   # .venv + pipeline deps + web deps
make pull      # download Housing Database, PLUTO, NTA boundaries (~250 MB, a few minutes)
make build     # compute metrics → data/processed/ and web/public/data/
make test      # metric unit tests + sanity checks vs. DCP's published totals
make dev       # http://localhost:5173  (home page; #BK0101 = Greenpoint, #compare, #lot/<BBL>)
```

Optional: put a Socrata app token in `.env` (see `.env.example`) to avoid throttling.

## Layout

```
pipeline/   Python + DuckDB: download.py (raw pulls + manifest), stage.py (types, lot→NTA), metrics.py (methodology), build.py (JSON for the site)
web/        React + Vite + TypeScript static site (MapLibre map, Recharts charts)
docs/       methodology, data sources, decisions, field references
data/       raw/ and processed/ (gitignored, reproducible)
```

## Status

Every neighborhood page is generated, and Greenpoint (BK0101) has been checked by hand. Done: the citywide comparison, recent DOB NOW filings (refreshed weekly), lot-level map tiles on Cloudflare R2, and address lookup (type an address → that lot's zoning summary plus what's coming within ¼–1 mile). Next: Phase 4 (rezonings, affordable housing layers, combined zoning lots) and Phase 5 polish.

Address lookup needs `GEOCLIENT_SUBSCRIPTION_KEY` (root `.env` for `make dev`, Vercel project environment variables in production).

Lot tiles and lot detail files are rebuilt only for a new PLUTO release: update `RELEASES["pluto"]` and the MapPLUTO URL in `pipeline/nychousing/config.py`, then `make tiles` (needs `tippecanoe` and the R2 keys in `.env`).
