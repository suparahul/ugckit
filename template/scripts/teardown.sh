#!/usr/bin/env bash
# Stage R4, the read under the teardown. Per app: the top promotional posts across all its
# harvested creators, read frame by frame (a video) or slide by slide (a photo post) into
# <handle>/<post-id>/notes.md, then <app>/TOP-POSTS.md: one row a post, with its verbatim
# hook and the path to its notes. The agent then writes <app>/TEARDOWN.md from them (the
# teardown skill). Costs no Monid: the harvest already downloaded the media of every
# promotional post, so this fetches nothing.
#
# Usage: scripts/teardown.sh <project> [app] [--top N] [--with handle[,handle...]]
#   app      one app; without it, every app with a harvested creator
#   --top N  the N biggest promotional posts of the app, by views (default 10)
#   --with   creators the user named (optional): their top 3 posts join the read too
#
# A post is read when it is in promo.tsv of a creator above the bar and clears the bar
# itself: at least 10k views or 100 likes (READ_VIEWS, READ_LIKES; the same as the creator bar of the harvest). Resumable: a notes.md on
# disk is not read again. Without a claude CLI, <post-id>/notes.todo holds the read for the
# agent to do itself; re-run the script after it writes notes.md.
set -euo pipefail

usage() { echo "usage: $0 <project> [app] [--top N] [--with handle,...]" >&2; exit 2; }
[ $# -ge 1 ] || usage
NAME=$1; shift
ONLY_APP=""; TOPN=10; WITH=""
while [ $# -gt 0 ]; do
  case "$1" in
    --top)  [ $# -ge 2 ] || usage; TOPN=$2; shift 2 ;;
    --with) [ $# -ge 2 ] || usage; WITH=$(printf '%s' "$2" | sed 's/@//g'); shift 2 ;;
    -*)     usage ;;
    *)      ONLY_APP=$1; shift ;;
  esac
done

SCRIPTS="$(cd "$(dirname "$0")" && pwd)"
. "$SCRIPTS/monid.sh"
RDIR="$(research_dir "$NAME")"
READ_VIEWS=${READ_VIEWS:-10000}
READ_LIKES=${READ_LIKES:-100}
HEADLESS=1; command -v claude >/dev/null 2>&1 || HEADLESS=0

# The posts to read: app, handle, post id, kind, views, likes; per app the top N good
# performers by views, then the named creators' top 3 that are not in it yet.
PICK=$(python3 - "$PROJ_ROOT/pipeline/state/pipeline.json" "$NAME" "$RDIR" "$ONLY_APP" "$TOPN" "$WITH" "$READ_VIEWS" "$READ_LIKES" <<'PY'
import csv, json, os, sys
state, name, rdir, only, topn, withs, bv, bl = sys.argv[1:9]
topn, bv, bl = int(topn), int(bv), int(bl)
named = [h for h in withs.split(",") if h]
p = (json.load(open(state)).get("projects") or {}).get(name)
if not p:
    sys.exit(f"unknown project '{name}' -- run: scripts/state.py init {name}")
apps = (p.get("research") or {}).get("apps") or {}
if only and only not in apps:
    sys.exit(f"'{only}' is not in the app ledger -- run: scripts/state.py apps {name}")
for app, row in apps.items():
    if only and app != only:
        continue
    good, older = [], []
    for h, r in (row.get("handles") or {}).items():
        if r.get("harvested") != "yes" or r.get("bar") == "below":
            continue
        f = os.path.join(rdir, app, h, "promo.tsv")
        if not os.path.exists(f):
            older.append(h)
            continue
        for x in csv.DictReader(open(f), delimiter="\t"):
            v, l = int(x["views"] or 0), int(x["likes"] or 0)
            if v >= bv or l >= bl:
                good.append((h, x["id"], x["kind"], v, l))
    if older:
        print(f"{app}: no promo.tsv (the older harvest), not read: {', '.join(older)}", file=sys.stderr)
    good.sort(key=lambda t: -t[3])
    picked = good[:topn]
    for h in named:
        mine = [t for t in good if t[0] == h]
        if not mine:
            if h in (row.get("handles") or {}):
                print(f"{app}: @{h} has no promotional post that clears the bar", file=sys.stderr)
            continue
        picked += [t for t in mine[:3] if t not in picked]
    for t in picked:
        print("\t".join([app] + [str(x) for x in t]))
PY
)
[ -n "$PICK" ] || { echo "nothing to read: no harvested promotional post clears the bar -- run: scripts/harvest.sh $NAME" >&2; exit 1; }

echo "teardown read: $(printf '%s\n' "$PICK" | grep -c . || true) posts across $(printf '%s\n' "$PICK" | cut -f1 | sort -u | grep -c . || true) apps"
LAST_APP=""
while IFS=$'\t' read -r APP HANDLE ID KIND VIEWS LIKES; do
  [ "$APP" = "$LAST_APP" ] || { echo; echo "===== $APP ====="; LAST_APP=$APP; }
  P="$RDIR/$APP/$HANDLE/$ID"
  NOTES="$P/notes.md"
  echo "  -- @$HANDLE $ID  $VIEWS views"
  [ -s "$NOTES" ] && { rm -f "$P/notes.todo" "$P"/sheet_*.png; continue; }
  # `|| true` on every glob-into-substitution: an unmatched glob makes ls fail, and under
  # `set -e` with pipefail that kills the whole run, silently.
  if ls "$P"/slide-*.jpg >/dev/null 2>&1; then
    FILES=$(ls "$P"/slide-*.jpg 2>/dev/null | tr '\n' ' ' || true)
    EXTRA="This is a photo post -- a slideshow, not a video. The slides are in order."
  elif [ -s "$P/video.mp4" ]; then
    ls "$P"/sheet_*.png >/dev/null 2>&1 || ffmpeg -nostdin -y -loglevel error -i "$P/video.mp4" \
      -vf "fps=1,scale=270:480,tile=4x4:padding=4:color=white" "$P/sheet_%02d.png"
    FILES=$(ls "$P"/sheet_*.png 2>/dev/null | tr '\n' ' ' || true)
    EXTRA="These are 4x4 contact sheets at 1 frame per second, read left to right, top to bottom."
  else
    FILES=""
  fi
  [ -n "$FILES" ] || { echo "     no media on disk -- the harvest did not download it; re-run harvest.sh for @$HANDLE"; continue; }
  PROMPT="Read these with the Read tool: $FILES

$EXTRA They are one TikTok post by @$HANDLE with $VIEWS views ($ID), a post that promotes $APP.

Write $NOTES -- nothing else, no commentary in your reply -- with exactly these sections:

## Post
one line: handle, views, video or photo post, how many slides or roughly how long.

## Hook
the on-screen hook of the first frame or the first slide, on one line, in double quotes,
transcribed EXACTLY: original spelling, capitalisation, typos, emoji. (no text) when there
is none, (unreadable) when you cannot make it out.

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
  if [ "$HEADLESS" = 1 ]; then
    echo "     writing notes.md ($HOOK_MODEL)"
    claude --model "$HOOK_MODEL" --allowedTools "Read,Write,Glob" -p "$PROMPT" >/dev/null 2>&1 \
      || echo "     notes failed -- re-run to retry"
  else
    # The sheets stay until notes.md exists, because they are what the agent has to read.
    printf '%s\n' "$PROMPT" > "$P/notes.todo"
    echo "     claude CLI not found -- notes.todo written: read the frames yourself, write notes.md"
  fi
  # The frames were scaffolding. The mp4 and the slides are the asset and stay.
  [ -s "$NOTES" ] && rm -f "$P"/sheet_*.png "$P/notes.todo"
done <<< "$PICK"

# TOP-POSTS.md per app: the posts read, biggest first, with the hook from each notes.md.
printf '%s\n' "$PICK" | python3 - "$RDIR" <<'PY'
import os, re, sys
rdir = sys.argv[1]
by = {}
for line in sys.stdin.read().splitlines():
    if line.strip():
        app, h, i, kind, v, l = line.split("\t")
        by.setdefault(app, []).append((h, i, kind, int(v), int(l)))
for app, rows in by.items():
    out = [f"# {app}: the top promotional posts, read", "",
           "Written by scripts/teardown.sh. The hook is verbatim from each notes.md; the numbers are from promo.tsv.", "",
           "| # | Creator | Post | Kind | Views | Likes | Hook | Notes |", "|---|---|---|---|---|---|---|---|"]
    todo = 0
    for n, (h, i, kind, v, l) in enumerate(sorted(rows, key=lambda t: -t[3]), 1):
        rel = f"{h}/{i}/notes.md"
        f = os.path.join(rdir, app, rel)
        hook = "(not read yet)"
        if os.path.exists(f):
            m = re.search(r"^##\s+Hook\s*\n+(.+?)\s*$", open(f).read(), re.M)
            hook = m.group(1).strip() if m else "(no Hook section)"
        else:
            todo += 1
        hook = hook.replace("|", "\\|")
        out.append(f"| {n} | @{h} | {i} | {kind} | {v} | {l} | {hook} | {rel if os.path.exists(f) else '-'} |")
    open(os.path.join(rdir, app, "TOP-POSTS.md"), "w").write("\n".join(out) + "\n")
    print(f"{app}: TOP-POSTS.md, {len(rows)} posts" + (f", {todo} not read yet" if todo else ""))
PY

echo
echo "next: the teardown skill -- write <app>/TEARDOWN.md from TOP-POSTS.md, the notes.md and the harvest files."
