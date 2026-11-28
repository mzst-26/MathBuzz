#!/usr/bin/env bash
# Every check of the v3 refactor: the style checker on converted files, the backend tests (unittest and
# pytest) and the web checks (tsc, vitest, a build into a temporary folder so web/dist is never touched).
#
#   tools/check_all.sh            everything
#   tools/check_all.sh --style    only the style checker
#   tools/check_all.sh --backend  only the backend tests
#   tools/check_all.sh --web      only the web checks
#
# The converted files are the rows of docs/STYLE_PROGRESS.md whose status is "converted".
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY="$(command -v python3)"

STYLE=0; BACKEND=0; WEB=0
for a in "$@"; do
  case "$a" in
    --style) STYLE=1 ;;
    --backend) BACKEND=1 ;;
    --web) WEB=1 ;;
    *) echo "unknown option $a"; exit 2 ;;
  esac
done
if [ "$STYLE$BACKEND$WEB" = "000" ]; then STYLE=1; BACKEND=1; WEB=1; fi

failed=()

if [ "$STYLE" = 1 ]; then
  echo "== style: the style checker's own tests"
  "$PY" -m unittest -q tools/test_stylecheck.py || failed+=("stylecheck tests")
  echo "== style: converted files (docs/STYLE_PROGRESS.md)"
  files=()
  while IFS= read -r f; do files+=("$f"); done < <(awk -F'|' '
    NF >= 4 {
      path = $2; status = $3
      gsub(/[ `]/, "", path); gsub(/ /, "", status)
      if (status == "converted" && path ~ /\.py$/) print path
    }' docs/STYLE_PROGRESS.md)
  missing=0
  for f in "${files[@]}"; do
    if [ ! -f "$f" ]; then echo "listed as converted but missing: $f"; missing=1; fi
  done
  [ "$missing" = 0 ] || failed+=("converted files missing")
  if [ "${#files[@]}" -gt 0 ]; then
    "$PY" tools/stylecheck.py "${files[@]}" || failed+=("stylecheck")
  fi
  echo "${#files[@]} converted file(s) checked"
fi

if [ "$BACKEND" = 1 ]; then
  echo "== backend: unittest"
  (cd backend && "$PY" -m unittest discover -s tests -t tests -q) || failed+=("unittest")
  echo "== backend: pytest (also runs the unittest classes)"
  (cd backend && "$PY" -m pytest -q -p no:cacheprovider) || failed+=("pytest")
fi

if [ "$WEB" = 1 ]; then
  if command -v npm >/dev/null 2>&1 && [ -d web/node_modules ]; then
    out="$(mktemp -d)"
    echo "== web: tsc, vitest, build (into $out)"
    (cd web && npx --no-install tsc --noEmit) || failed+=("tsc")
    (cd web && npx --no-install vitest run) || failed+=("vitest")
    (cd web && npx --no-install vite build --outDir "$out" --emptyOutDir >/dev/null) || failed+=("vite build")
    rm -rf "$out"
  else
    echo "== web: skipped (npm or web/node_modules missing; run: cd web && npm ci)"
    failed+=("web skipped")
  fi
fi

if [ "${#failed[@]}" -gt 0 ]; then
  echo "FAILED: ${failed[*]}"
  exit 1
fi
echo "all checks passed"
