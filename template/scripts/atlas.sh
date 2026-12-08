#!/usr/bin/env bash
# The Atlas: everything the research half scraped, on one surface.
#
#   scripts/atlas.sh            install on first run, rebuild the index, serve on :3210
#   scripts/atlas.sh --index    rebuild the index only, print what it found
#   scripts/atlas.sh --dev      serve the development server instead, to change the Atlas itself
#   scripts/atlas.sh --open <path>   send the open Atlas to a page, e.g. "/posts?app=catwise&tab=unheld"
#
# The Atlas is live while it runs: it watches research/, apps/ and the ledger, re-indexes
# on a write, and the open page shows the new data with no reload (atlas/lib/live.ts).
# --open writes atlas/data/live-open.json; every open page goes to the path.
#
# It serves a production build (next start): every page is compiled once, at the build,
# not on its first visit, and renders two to three times faster than under next dev. The
# build runs only when the Atlas code changed since the last one (about 20 seconds). The
# data is read per request, so a re-index needs no rebuild.
#
# Node 22.18+ is optional for ugckit as a whole -- only this needs it (the studio build,
# scripts/build-production.mjs, imports the .ts files of lib/, which Node runs from
# 22.18). node_modules lives in atlas/ and is ignored by git; install.sh installs it, so
# the Atlas setup opens in its first turn does not wait for it. Missing or older than package.json, it is installed here.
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

if [ "${1:-}" = "--open" ]; then
  P="${2:-}"
  case "$P" in
    /*) ;;
    http://*/*) P="/${P#http://*/}" ;;   # a full localhost link: its path
    *) echo "usage: scripts/atlas.sh --open </path?query>   e.g. /posts?app=<slug>&tab=unheld" >&2; exit 1 ;;
  esac
  mkdir -p "$ATLAS/data"
  OPEN_PATH="$P" OUT="$ATLAS/data/live-open.json" node -e '
    const fs = require("fs"); const out = process.env.OUT; const tmp = out + ".tmp";
    fs.writeFileSync(tmp, JSON.stringify({ path: process.env.OPEN_PATH, at: Date.now() }) + "\n");
    fs.renameSync(tmp, out);'
  if command -v curl >/dev/null 2>&1 && [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 "http://localhost:$PORT/favicon.ico" 2>/dev/null)" = "000" ]; then
    echo "the Atlas is not running: start it (scripts/atlas.sh, in the background), then give the user http://localhost:$PORT$P" >&2
    exit 0
  fi
  echo "the open Atlas goes to http://localhost:$PORT$P"
  exit 0
fi

cd "$ATLAS"
if [ ! -d node_modules ] || [ ! node_modules/.package-lock.json -nt package.json ]; then
  echo "installing the Atlas dependencies (a minute or two, ~370 MB, once)"
  npm install --no-fund --no-audit --loglevel=error
  touch node_modules/.package-lock.json   # the mark the check above compares with package.json
fi

echo "== indexing research/ =="
node scripts/build-index.mjs

[ "${1:-}" = "--index" ] && exit 0

if [ "${1:-}" = "--dev" ]; then
  echo
  echo "== serving the development server http://localhost:$PORT  (Ctrl-C stops it) =="
  echo "   pages compile on their first visit and reload when their code changes: slow, for work on the Atlas only"
  rm -f .next/BUILD_ID   # next dev writes into .next: the next plain start builds again
  exec npx next dev -p "$PORT"
fi

# The code the build is made from; newer than the last build means build again.
if [ ! -f .next/BUILD_ID ] || [ -n "$(find app components lib src next.config.mjs tsconfig.json package.json package-lock.json -newer .next/BUILD_ID -print -quit 2>/dev/null)" ]; then
  echo
  echo "== building the Atlas (its code changed since the last build; about 20 seconds) =="
  npx next build
fi

# The first read of an app's posts hashes its video takes, once per start: ask for each
# studio in the background, so that wait is not the user's first click.
if command -v curl >/dev/null 2>&1; then
  ( for _ in $(seq 1 60); do curl -s -o /dev/null "http://localhost:$PORT/" && break; sleep 1; done
    for f in data/production-*.json; do
      [ -e "$f" ] || continue
      s="${f#data/production-}"; curl -s -o /dev/null "http://localhost:$PORT/production/${s%.json}"
    done ) >/dev/null 2>&1 &
fi

echo
echo "== serving http://localhost:$PORT  (Ctrl-C stops it) =="
echo "   the index is rebuilt every time this starts; while it runs, re-index with: scripts/atlas.sh --index"
exec npx next start -p "$PORT"
