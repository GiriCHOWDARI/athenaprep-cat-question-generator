#!/usr/bin/env bash
# Build the folder that Catalyst AppSail deploys: app code + data + Linux wheels.
# Usage: bash scripts/build_appsail.sh            -> build/appsail/
# Works from macOS/Windows (WSL) too: pip fetches manylinux wheels for Python 3.12.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/build/appsail"
PYVER="${APPSAIL_PYTHON:-3.12}"
rm -rf "$OUT" && mkdir -p "$OUT"
cp -r "$ROOT/app.py" "$ROOT/catqgen" "$ROOT/data" "$OUT/"
cp "$ROOT/deploy/catalyst/app-config.json" "$OUT/app-config.json"
python3 -m pip install --quiet --target "$OUT" \
  --platform manylinux2014_x86_64 --implementation cp --python-version "$PYVER" --only-binary=:all: \
  -r "$ROOT/requirements-appsail.txt"
find "$OUT" -name __pycache__ -prune -exec rm -rf {} +
# scipy/sympy test suites are dead weight; numpy and sklearn import from theirs at runtime, so keep those.
for d in scipy sympy; do find "$OUT/$d" -type d -name tests -prune -exec rm -rf {} + 2>/dev/null || true; done
echo "Built $OUT ($(du -sh "$OUT" | cut -f1))"
