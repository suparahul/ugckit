#!/usr/bin/env bash
# R1: the icon and the store name of a competitor app, for the competitor slots on the canvas.
#
#   scripts/app-icon.sh <project> <app> ["<store name>"]     search the App Store by name
#   scripts/app-icon.sh <project> <app> --id <App Store id>   the exact listing
#
# Free: the iTunes Search API (or its lookup by id), no key and no Monid. Run it right
# after `state.py app <project> <app>`, so the app's slot on the canvas fills with its
# icon and name. The name search takes the first iPhone app the store returns for the
# name (the app's ledger name with no name given): check the name it prints, and use
# --id when it is the wrong app.
#
# Writes research/<project>/<app>/icon.jpg and store.json ({ name, seller, id, url,
# genre, source, checked }). The Atlas takes icon.jpg as the app's logo until the app's
# own TikTok account gives one (atlas/scripts/build-index.mjs).
set -euo pipefail

[ $# -ge 2 ] || { echo "usage: $0 <project> <app> [\"<store name>\" | --id <id>]" >&2; exit 2; }
NAME=$1; APP=$2; shift 2
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="$ROOT/research/$NAME/$APP"
COUNTRY="${COUNTRY:-us}"

if [ "${1:-}" = "--id" ]; then
  [[ "${2:-}" =~ ^[0-9]+$ ]] || { echo "the App Store id is the number after /id in the listing URL" >&2; exit 2; }
  URL="https://itunes.apple.com/lookup?id=$2&country=$COUNTRY"
else
  TERM_="${1:-$(printf '%s' "$APP" | tr '-' ' ')}"
  Q=$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1]))' "$TERM_")
  URL="https://itunes.apple.com/search?term=$Q&entity=software&limit=1&country=$COUNTRY"
fi

mkdir -p "$DIR"
TMP="$DIR/store.src"
curl -sfL --max-time 30 "$URL" -o "$TMP" || { rm -f "$TMP"; echo "the App Store did not answer -- check the network, then the same command" >&2; exit 1; }
ART=$(python3 - "$TMP" "$DIR/store.json" "$URL" <<'PY'
import json, sys, time
src, out, url = sys.argv[1:4]
r = (json.load(open(src)).get("results") or [None])[0]
if not r:
    sys.exit("the App Store has no app for that -- give the store name in quotes, or --id <id>")
json.dump({"name": r.get("trackName"), "seller": r.get("sellerName"), "id": r.get("trackId"),
           "url": r.get("trackViewUrl"), "genre": r.get("primaryGenreName"), "source": url,
           "checked": time.strftime("%Y-%m-%d")}, open(out, "w"), indent=2)
open(out, "a").write("\n")
print(r.get("artworkUrl512") or r.get("artworkUrl100") or "")
sys.stderr.write(f"{r.get('trackName')} -- {r.get('sellerName')} -- {r.get('primaryGenreName')} -- {r.get('trackViewUrl')}\n")
PY
) || { rm -f "$TMP"; exit 1; }
rm -f "$TMP"

if [ -n "$ART" ] && curl -sfL --max-time 30 -o "$DIR/icon.src" "$ART" \
   && ffmpeg -y -loglevel error -i "$DIR/icon.src" -vf "scale=256:256" -q:v 2 "$DIR/icon.jpg"; then
  echo "-> $DIR/icon.jpg and store.json. Is that the right app? If not: $0 $NAME $APP --id <id>"
else
  echo "the icon was not fetched; store.json is written. The slot shows the name alone." >&2
fi
rm -f "$DIR/icon.src"
