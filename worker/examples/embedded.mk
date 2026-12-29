# Run on the build host. Only the TTF and its license go into the device image.
# make -f worker/examples/embedded.mk SUBSET_ORIGIN=http://127.0.0.1:8787
# make -f worker/examples/embedded.mk INPUT=labels.txt PRESET=jis2 OUTPUT=labels.ttf
# make -f worker/examples/embedded.mk INPUT=labels.txt PRESET= OUTPUT=labels.ttf

SUBSET_ORIGIN ?=
FAMILY ?= normal
WEIGHT ?= 400
PRESET ?= jis1
INPUT ?=
OUTPUT ?= device.ttf

export SUBSET_ORIGIN FAMILY WEIGHT PRESET INPUT OUTPUT

.PHONY: subset
subset:
	@set -eu; \
	: "$${SUBSET_ORIGIN:?Set SUBSET_ORIGIN to the subset server URL}"; \
	url="$${SUBSET_ORIGIN%/}/$$FAMILY/$$WEIGHT.ttf"; \
	if [ -n "$$PRESET" ]; then url="$$url?preset=$$PRESET"; fi; \
	set --; \
	if [ -n "$$INPUT" ]; then \
	  set -- -H 'Content-Type: text/plain; charset=utf-8' --data-binary "@$$INPUT"; \
	fi; \
	tmp=$$(mktemp "$$OUTPUT.tmp.XXXXXX"); \
	trap 'rm -f "$$tmp" "$$tmp.headers"' EXIT; \
	status=$$(curl -sS --max-time 60 -D "$$tmp.headers" -o "$$tmp" -w '%{http_code} %{content_type}' "$$@" "$$url"); \
	if [ "$$status" != '200 font/ttf' ] || [ "$$(od -An -tx1 -N4 "$$tmp" | tr -d '[:space:]')" != 00010000 ]; then \
	  echo "Expected a TTF, got HTTP $$status" >&2; \
	  case "$$status" in *application/json*) head -c 1024 "$$tmp" >&2; echo >&2;; esac; \
	  exit 1; \
	fi; \
	awk 'tolower($$1) == "x-subset-missing:" { codes = $$2 } \
	     tolower($$1) == "x-subset-missing-count:" { n = $$2 + 0 } \
	     END { if (codes) { sub(/\r$$/, "", codes); print "Warning: missing characters (" n "): " codes } }' "$$tmp.headers" >&2; \
	mv "$$tmp" "$$OUTPUT"
