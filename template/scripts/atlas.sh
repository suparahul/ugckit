#!/usr/bin/env bash
# The Atlas: everything the research half scraped, on one surface.
#
#   scripts/atlas.sh            install on first run, rebuild the index, serve on :3210
#   scripts/atlas.sh --index    rebuild the index only, print what it found
#
# Node 22.18+ is optional for ugckit as a whole -- only this needs it (the studio build,
# scripts/build-production.mjs, imports the .ts files of lib/, which Node runs from
# 22.18). node_modules lives in atlas/ and is ignored by git; install.sh installs it, so
# the first look at the research does not wait for it. Missing or older than package.json, it is installed here.
set -euo pipefail

SCRIPTS="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPTS/.." && pwd)"
ATLAS="$ROOT/atlas"
PORT="${ATLAS_PORT:-3210}"

command -v node >/dev/null 2>&1 || {
  echo "node not found -- the Atlas needs Node 22.18+: https://nodejs.org (or: brew install node)" >&2; exit 1; }
node -e "const [a,b]=process.versions.node.split('.').map(Number); process.exit(a>22||(a===22&&b>=18)?0:1)" \
  || { echo "node $(node --version) is too old -- the Atlas needs 22.18+" >&2; exit 1; }
[ -d "$ATLAS" ] || { echo "no atlas/ folder -- re-run install.sh" >&2; exit 1; }

cd "$ATLAS"
if [ ! -d node_modules ] || [ ! node_modules/.package-lock.json -nt package.json ]; then
  echo "installing the Atlas dependencies (a minute or two, ~370 MB, once)"
  npm install --no-fund --no-audit --loglevel=error
  touch node_modules/.package-lock.json   # the mark the check above compares with package.json
fi

echo "== indexing research/ =="
node scripts/build-index.mjs

[ "${1:-}" = "--index" ] && exit 0

echo
echo "== serving http://localhost:$PORT  (Ctrl-C stops it) =="
echo "   the index is rebuilt every time this starts; while it runs, re-index with: scripts/atlas.sh --index"
exec npx next dev -p "$PORT"
