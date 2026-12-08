#!/usr/bin/env bash
# Stage R4: going deeper on the creators the USER picks, after the harvest (in the Atlas or
# in chat). The harvest already downloaded every promotional post (video.mp4 or the slides);
# this reads them frame by frame into notes.md: the verbatim text, the beats, the style.
#
#   scripts/deepen.sh <project> <app> <handle>[,handle...] [topN=3]   those creators
#   scripts/deepen.sh <project> <app> --deep [topN=3]                 every creator marked
#                                                                     deep (state.py handle-set
#                                                                     <project> <app> <h> deep yes)
#
# The posts: the creator's top N promotional posts by views (promo.tsv). A creator harvested
# before promo.tsv existed: its top N posts by views. A media file not on disk yet is
# pulled (scripts/lib/post-media.sh). Costs no Monid. RULE 12: the urls expire, so a post
# not downloaded at the harvest has to be pulled in the same week.
set -euo pipefail

[ $# -ge 3 ] || { echo "usage: $0 <project> <app> <handle,...|--deep> [topN]" >&2; exit 2; }
NAME=$1; APP=$2; WHO=$3; TOPN=${4:-3}

SCRIPTS="$(cd "$(dirname "$0")" && pwd)"
. "$SCRIPTS/monid.sh"
. "$SCRIPTS/lib/post-media.sh"
DIR="$(research_dir "$NAME")/$APP"
STATE="$SCRIPTS/state.py"

if [ "$WHO" = "--deep" ]; then
  HANDLES=$(python3 "$STATE" handles "$NAME" "$APP" | awk -F'\t' '$5=="yes" {print $1}')
  [ -n "$HANDLES" ] || { echo "no creators marked deep -- ask the user which ones, then: state.py handle-set $NAME $APP <handle> deep yes" >&2; exit 1; }
else
  HANDLES=$(printf '%s' "$WHO" | tr ',' ' ' | sed 's/@//g')
fi
BELOW=$(python3 - "$PROJ_ROOT/pipeline/state/pipeline.json" "$NAME" "$APP" <<'PY'
import json, sys
p = (json.load(open(sys.argv[1])).get("projects") or {}).get(sys.argv[2]) or {}
hs = (((p.get("research") or {}).get("apps") or {}).get(sys.argv[3]) or {}).get("handles") or {}
print(" ".join(h for h, r in hs.items() if r.get("bar") == "below"))
PY
)

for HANDLE in $HANDLES; do
  H="$DIR/$HANDLE"
  JSON="$H/posts.json"
  echo
  echo "===== $HANDLE ====="
  case " $BELOW " in *" $HANDLE "*) echo "  below the bar: only its popular posts were pulled, nothing to read"; continue ;; esac
  [ -s "$JSON" ] || { echo "  not harvested -- run: scripts/harvest.sh $NAME $APP $HANDLE" >&2; continue; }
  python3 "$STATE" handle-set "$NAME" "$APP" "$HANDLE" deep yes >/dev/null

  SHORT=$(python3 - "$H" "$TOPN" <<'PY'
import csv, json, os, sys
h, topn = sys.argv[1], int(sys.argv[2])
p = os.path.join(h, "promo.tsv")
if os.path.exists(p):
    rows = sorted(csv.DictReader(open(p), delimiter="\t"), key=lambda r: -int(r["views"] or 0))
    ids = [(r["id"], r["views"]) for r in rows]
else:
    rows = sorted((r for r in json.load(open(os.path.join(h, "posts.json"))) if isinstance(r, dict)),
                  key=lambda r: -(r.get("views") or 0))
    ids = [(str(r.get("id")), str(r.get("views") or 0)) for r in rows]
for i, v in ids[:topn]:
    print(f"{i}\t{v}")
PY
)
  [ -n "$SHORT" ] || { echo "  no promotional posts in promo.tsv"; continue; }

  while IFS=$'\t' read -r ID VIEWS; do
    P="$H/$ID"
    echo "  -- $ID  $VIEWS views"
    if ! ls "$P"/slide-*.jpg >/dev/null 2>&1 && [ ! -s "$P/video.mp4" ]; then
      pull_post "$JSON" "$H" "$ID" || continue
    fi
    if [ -s "$P/video.mp4" ] && ! ls "$P"/sheet_*.png >/dev/null 2>&1 && [ ! -s "$P/notes.md" ]; then
      ffmpeg -nostdin -y -loglevel error -i "$P/video.mp4" \
        -vf "fps=1,scale=270:480,tile=4x4:padding=4:color=white" "$P/sheet_%02d.png"
    fi

    NOTES="$P/notes.md"
    [ -s "$NOTES" ] && { rm -f "$P/notes.todo" "$P"/sheet_*.png; continue; }
    # `|| true` on every glob-into-substitution: an unmatched glob makes ls fail, and
    # under `set -e` with pipefail that kills the whole run mid-account, silently.
    if ls "$P"/slide-*.jpg >/dev/null 2>&1; then
      FILES=$(ls "$P"/slide-*.jpg 2>/dev/null | tr '\n' ' ' || true)
      EXTRA="This is a photo post -- a slideshow, not a video. The slides are in order."
    else
      FILES=$(ls "$P"/sheet_*.png 2>/dev/null | tr '\n' ' ' || true)
      EXTRA="These are 4x4 contact sheets at 1 frame per second, read left to right, top to bottom."
    fi
    [ -n "$FILES" ] || continue
    PROMPT="Read these with the Read tool: $FILES

$EXTRA They are one TikTok post by @$HANDLE with $VIEWS views ($ID), a post that promotes $APP.

Write $NOTES -- nothing else, no commentary in your reply -- with exactly these sections:

## Post
one line: handle, views, video or photo post, how many slides or roughly how long.

## Verbatim on-screen text
every piece of text that appears, in order, transcribed EXACTLY: original spelling,
capitalisation, typos, emoji. Do not translate or tidy. Note where each one appears.

## Structure
beat by beat -- what happens and when. For a video give timestamps in seconds; for a
slideshow give the slide number. Say where the app comes in and how.

## Visual style
shot type, setting, who is on camera, how it was filmed and cut, any app or UI on screen.

## Notes
why this one worked, in two or three sentences, grounded in what you can actually see.

Add a '## Problems' section only if something is unreadable or missing."
    if command -v claude >/dev/null 2>&1; then
      echo "     writing notes.md ($HOOK_MODEL)"
      claude --model "$HOOK_MODEL" --allowedTools "Read,Write,Glob" -p "$PROMPT" >/dev/null 2>&1 \
        || echo "     notes failed -- re-run to retry"
    else
      # No claude CLI: the agent running this does the reading itself. The sheets stay
      # until notes.md exists, because they are what it has to read.
      printf '%s\n' "$PROMPT" > "$P/notes.todo"
      echo "     claude CLI not found -- notes.todo written: read the frames yourself, write notes.md"
    fi
    # The frames were scaffolding. The mp4 and the slides are the asset and stay.
    [ -s "$NOTES" ] && rm -f "$P"/sheet_*.png "$P/notes.todo"
  done <<< "$SHORT"
done

echo
echo "next: the teardown skill -- it reads promo.tsv, index.tsv and every notes.md."
