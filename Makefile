SHELL := /bin/bash

PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
NODE ?= node
# Prefer the optional project-local Node runtime without changing the user shell.
ifneq ($(wildcard .venv-node/bin/node),)
export PATH := $(CURDIR)/.venv-node/bin:$(PATH)
endif
PYTHONPATH := src
PY := PYTHONPATH=$(PYTHONPATH) $(PYTHON)

# One font job per weight (each bakes Noto once for both families).
FONT_JOBS ?= 4
WEBFONT_JOBS ?= 6
NPM_PACKAGE_DIR := dist/release/npm
NPM_PUBLISH_FLAGS ?= --access public
NPM_CACHE ?= $(CURDIR)/.npm-cache

.PHONY: all clean \
        masters font variable variable-webfont preview verify-edge-instances \
        webfont webfont-benchmark \
        release npm-pack npm-publish-dry-run npm-publish \
        site serve worker-assets

# Default: produce everything publishable.
all: release


# ---------------------------------------------------------------------------
# src/font  —  TTF for both families × all weights
# ---------------------------------------------------------------------------

# Outputs land under dist/ttf/<Family>/. Web delivery goes through
# `make webfont` (subset WOFF2 served via unicode-range), not full WOFF2.
masters:
	$(PY) -m font.variable_direct
	$(PY) -m font.noto_master

font:
	$(PY) -m font.build --jobs $(FONT_JOBS)

variable: masters
	$(PY) -m font.variable_inter
	$(PY) -m font.variable_yaku
	$(PY) -m font.variable_micro

variable-webfont: variable
	$(PY) -m webfont.variable --jobs $(WEBFONT_JOBS)

# Static fonts and the complete local site, without release packaging.
preview: font site

verify-edge-instances:
	$(PY) -m font.build --jobs $(FONT_JOBS) all Thin ExtraBold
	$(PY) -m font.verify_edge_instances


# ---------------------------------------------------------------------------
# src/webfont  —  unicode-range subsetting + benchmark
# ---------------------------------------------------------------------------

webfont: font
	$(PY) -m webfont.build --all --clean --strategy google-japanese --jobs $(WEBFONT_JOBS)

# Throttled fetch comparison of the slicing plan against the full WOFF2.
# Runs the single-Regular pipeline (webfont.build without --all) which
# generates the full WOFF2 from the Regular TTF on demand into
# dist/webfont/GenInterfaceJP-Regular/, then drives benchmark.mjs.
# Independent of `make webfont` (which is the --all multi-weight path
# whose manifest shape differs from what benchmark.mjs reads). Only the
# normal Regular TTF is needed, so the other 15 TTFs are not rebuilt.
webfont-benchmark:
	$(PY) -m font.build normal Regular
	$(PY) -m webfont.build --clean --strategy google-japanese --jobs $(WEBFONT_JOBS)
	$(NODE) src/webfont/benchmark.mjs


# ---------------------------------------------------------------------------
# src/release  —  GitHub Release zips, npm package, Pages-hosted mirror
# ---------------------------------------------------------------------------

release: webfont variable-webfont
	$(PY) -m release.build

# Inspect the npm package that will be published (no upload, no tarball).
npm-pack: release
	cd $(NPM_PACKAGE_DIR) && npm_config_cache=$(NPM_CACHE) npm pack --dry-run

# Validate npm publishing without actually uploading.
npm-publish-dry-run: release
	cd $(NPM_PACKAGE_DIR) && npm_config_cache=$(NPM_CACHE) npm publish --dry-run $(NPM_PUBLISH_FLAGS)

# Publish the generated webfont package to npm.
npm-publish: release
	cd $(NPM_PACKAGE_DIR) && npm_config_cache=$(NPM_CACHE) npm publish $(NPM_PUBLISH_FLAGS)


# ---------------------------------------------------------------------------
# site  —  Vite static demo site (loads webfont via jsDelivr at runtime)
# ---------------------------------------------------------------------------

# site/dist/ is also the GitHub Pages artifact (.github/workflows/pages.yml
# uploads it directly), so this single target serves both local builds and
# Pages deployments.
site:
	cd site && npm run build

# Local Vite dev server.
serve:
	cd site && npm run dev


# Stage the 16 TTFs from 'make font' independently of npm and Pages.
worker-assets:
	$(PY) worker/prepare.py


# ---------------------------------------------------------------------------
# Meta
# ---------------------------------------------------------------------------

clean:
	rm -rf dist/
	rm -rf site/dist/
