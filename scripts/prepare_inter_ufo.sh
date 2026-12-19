#!/bin/sh
# One-time preparation for the optional Inter 4.1 source experiment.
set -eu
cd "$(dirname "$0")/.."
base=dist/variable/ufo
checkout="$base/inter-9221beed3"
if [ -e "$checkout" ]; then
    echo "Inter checkout exists. Preserve edits and use scripts/inter_ufo.py." >&2
    exit 1
fi
mkdir -p "$base"
curl -fsSL https://codeload.github.com/rsms/inter/tar.gz/9221beed3 -o "$base/inter.tar.gz"
echo "e14bcbeb62aead4922f8136e5b091ca2b6ce6bde5b0569ceadf5942cac5b5972  $base/inter.tar.gz" | shasum -a 256 -c -
tar -xzf "$base/inter.tar.gz" -C "$base"
cd "$checkout"
uv venv --python 3.11 build/venv
build/venv/bin/python - <<'PY'
import json
from pathlib import Path
deps = json.loads(Path('Pipfile.lock').read_text())['default']
packages = """fontmake fonttools fontmath glyphslib glyphspkg skia-pathops defcon
ufo2ft ufolib2 openstep-plist booleanoperations pyclipper fontparts fontpens
mutatormath setuptools ttfautohint-py"""
Path('../pins.txt').write_text('\n'.join(k + deps[k]['version'] for k in packages.split()))
PY
uv pip install --python build/venv/bin/python -r ../pins.txt
touch build/venv/config2.stamp
make build/ufo-editable/Inter-Roman.designspace
ln -s ../../src/features build/ufo-editable/features
