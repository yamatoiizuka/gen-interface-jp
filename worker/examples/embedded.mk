# Run on the build host. Only the TTF and its license go into the device image.
# make -f worker/examples/embedded.mk SUBSET_ORIGIN=http://127.0.0.1:8787
# make -f worker/examples/embedded.mk INPUT=labels.txt SETS=digits OUTPUT=labels.ttf
SUBSET_ORIGIN ?=
FAMILY ?= normal
WEIGHT ?= 400
SETS ?= hiragana,katakana,latin,digits,symbols,jis1
INPUT ?=
OUTPUT ?= device.ttf

export SUBSET_ORIGIN FAMILY WEIGHT SETS INPUT OUTPUT

.PHONY: subset
subset:
	@set -eu; \
	: "$${SUBSET_ORIGIN:?Set SUBSET_ORIGIN to the subset server URL}"; \
	url="$${SUBSET_ORIGIN%/}/$$FAMILY/$$WEIGHT.ttf"; \
	if [ -n "$$SETS" ]; then url="$$url?sets=$$SETS"; fi; \
	set --; \
	if [ -n "$$INPUT" ]; then \
	  set -- -H 'Content-Type: text/plain; charset=utf-8' --data-binary "@$$INPUT"; \
	fi; \
	tmp=$$(mktemp "$$OUTPUT.tmp.XXXXXX"); \
	trap 'rm -f "$$tmp"' EXIT; \
	status=$$(curl -fsS --max-time 60 -o "$$tmp" -w '%{http_code} %{content_type}' "$$@" "$$url"); \
	if [ "$$status" != '200 font/ttf' ] || [ ! -s "$$tmp" ]; then \
	  echo "Expected a TTF, got $$status" >&2; exit 1; \
	fi; \
	mv "$$tmp" "$$OUTPUT"
