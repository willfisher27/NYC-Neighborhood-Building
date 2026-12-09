# NYC Housing Near You — one-command pipeline and site.
PY := .venv/bin/python
PIPE := cd pipeline && ../$(PY)

.PHONY: install pull build tiles acris test dev web-build check

install:            ## Python venv + pipeline deps + web deps
	python3 -m venv .venv
	$(PY) -m pip install -q -r pipeline/requirements.txt
	cd web && npm install

pull:               ## Download raw data (all datasets) into data/raw/
	$(PIPE) -m nychousing.download $(DATASETS)

build:              ## Build processed data + web/public/data JSON
	$(PIPE) -m nychousing.build

tiles:              ## Lot map tiles: download MapPLUTO if needed, build PMTiles, upload to R2 if missing (needs tippecanoe + R2 keys in .env)
	$(PIPE) -m nychousing.download --missing mappluto
	$(PIPE) -m nychousing.tiles ensure

acris:              ## Refresh the ACRIS zoning-lot documents from Open Data and update the R2 copy the deploy reads (needs R2 keys in .env)
	$(PIPE) -m nychousing.download --refresh-mirror acris_zoning

test:               ## Metric unit tests + sanity checks (sanity skips if not built)
	$(PIPE) -m pytest -q

dev:                ## Local dev server at http://localhost:5173
	cd web && npm run dev

web-build:          ## Production build of the static site into web/dist/
	cd web && npm run build

check: test web-build
