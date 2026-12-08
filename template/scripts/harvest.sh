#!/usr/bin/env bash
# Stage R3: the shallow pass. Metrics, cover frames and the on-screen hook off every
# cover, for every handle of one app.
# Usage: scripts/harvest.sh <project> <app> [handle[,handle...]|--all] [maxItems]
#        scripts/harvest.sh <project> --first [N] [maxItems]   pass 1: the top N handles of
#                                                              every app (default 3)
#        scripts/harvest.sh <project> --rest [maxItems]        pass 2: every other handle
#   maxItems defaults to 50. Around $0.02 an account at that setting.
#
# Breadth first: pass 1 gives every app in the ledger a cluster in the Atlas, which is the
# first app comparison; pass 2 fills in the rest of each network in the background. Both
# passes use the same maxItems, so no account is ever scraped twice. The top handles are
# the app's own account first, then the best post in candidates.tsv (R2).
#
# Only the creators the user checked are harvested (the network skill, § The user's check:
# state.py checked). An unchecked handle is skipped with a note, whichever way it is named.
# A creator already harvested under another app is copied from there, not paid for again.
#
# Serial by design (RULE 13) and resumable at every step: an account with posts.json
# is not re-scraped, a cover that is on disk is not re-downloaded, and a batch with a
# hooks-NN.md is not re-read. Interrupt it whenever; re-run it to continue.
set -euo pipefail

[ $# -ge 2 ] || { echo "usage: $0 <project> <app> [handle|--all] [maxItems]  |  $0 <project> --first [N] [maxItems]  |  $0 <project> --rest [maxItems]" >&2; exit 2; }
NAME=$1; APP=$2

if [ "$APP" = "--first" ] || [ "$APP" = "--rest" ]; then
  MODE=$APP; TOP=3
  if [ "$MODE" = "--first" ]; then TOP=${3:-3}; MAX=${4:-50}; else MAX=${3:-50}; fi
  case "$TOP$MAX" in *[!0-9]*) echo "N and maxItems are numbers" >&2; exit 2;; esac
  . "$(cd "$(dirname "$0")" && pwd)/monid.sh"
  PLAN=$(python3 - "$PROJ_ROOT/pipeline/state/pipeline.json" "$(research_dir "$NAME")" "$NAME" "$MODE" "$TOP" <<'PY'
import csv, json, os, sys
state, rdir, name, mode, top = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
p = (json.load(open(state)).get("projects") or {}).get(name)
if not p:
    sys.exit(f"unknown project '{name}' -- run: scripts/state.py init {name}")
def num(v):
    try:
        return int(float(v or 0))
    except ValueError:
        return 0
unchecked = 0
for app, row in (p.get("research") or {}).get("apps", {}).items():
    allh = row.get("handles") or {}
    hs = {h: r for h, r in allh.items() if r.get("checked") == "yes" or r.get("harvested") == "yes"}
    unchecked += len(allh) - len(hs)
    cand = {}
    f = os.path.join(rdir, app, "candidates.tsv")
    if os.path.exists(f):
        for r in csv.DictReader(open(f), delimiter="\t"):
            cand[r.get("handle", "")] = (num(r.get("best_views")), num(r.get("followers")))
    ranked = sorted(hs, key=lambda h: (hs[h].get("own") != "yes", *(-x for x in cand.get(h, (0, 0)))))
    pick = ranked[:top] if mode == "--first" else [h for h in ranked if hs[h].get("harvested") != "yes"]
    if pick:
        print(f"{app}\t{','.join(pick)}")
if unchecked:
    print(f"{unchecked} handles are not checked by the user yet and wait: scripts/state.py to-check {name}", file=sys.stderr)
PY
)
  [ -n "$PLAN" ] || { echo "nothing to harvest: no handles in the ledger$([ "$MODE" = --rest ] && echo ' that are not harvested yet')" >&2; exit 0; }
  N=$(printf '%s\n' "$PLAN" | cut -f2 | tr ',' '\n' | grep -c . || true)
  echo "$MODE: $N accounts across $(printf '%s\n' "$PLAN" | grep -c . || true) apps, $MAX posts each"
  # One app after another, one account at a time (RULE 13): the same script, per app.
  while IFS=$'\t' read -r A HS; do
    HARVEST_PASS=1 "$0" "$NAME" "$A" "$HS" "$MAX" || echo "  $A: stopped -- re-run the same command to continue"
  done <<< "$PLAN"
  echo
  if [ "$MODE" = "--first" ]; then
    echo "next: open the Atlas (the atlas skill): every app has a cluster now. Then start"
    echo "      scripts/harvest.sh $NAME --rest   in the background, and re-index the Atlas when it ends."
  else
    echo "next: scripts/atlas.sh --index, then scripts/deepen.sh $NAME <app> --rank, one app at a time"
  fi
  exit 0
fi

WHO=${3:---all}
MAX=${4:-50}

SCRIPTS="$(cd "$(dirname "$0")" && pwd)"
. "$SCRIPTS/monid.sh"
DIR="$(research_dir "$NAME")/$APP"
STATE="$SCRIPTS/state.py"
BATCH=12
python3 "$STATE" apps "$NAME" | cut -f1 | grep -qx "$APP" \
  || { echo "'$APP' is not in the app ledger -- run: scripts/state.py app $NAME $APP" >&2; exit 1; }

if [ "$WHO" = "--all" ]; then
  # Only handles with evidence are in the ledger. Rejected ones never reach here.
  HANDLES=$(python3 "$STATE" handles "$NAME" "$APP" | cut -f1)
  [ -n "$HANDLES" ] || { echo "no handles in the ledger for $APP — run the network skill first" >&2; exit 1; }
else
  HANDLES=$(printf '%s' "$WHO" | tr ',' ' ' | sed 's/@//g')
fi

# The user's check: only the handles the user confirmed (or harvested before the check existed).
CHECKED=$(python3 - "$PROJ_ROOT/pipeline/state/pipeline.json" "$NAME" "$APP" <<'PY'
import json, sys
p = (json.load(open(sys.argv[1])).get("projects") or {}).get(sys.argv[2]) or {}
hs = (((p.get("research") or {}).get("apps") or {}).get(sys.argv[3]) or {}).get("handles") or {}
print(" ".join(h for h, r in hs.items() if r.get("checked") == "yes" or r.get("harvested") == "yes"))
PY
)

COUNT=0
for HANDLE in $HANDLES; do
  case " $CHECKED " in *" $HANDLE "*) ;; *)
    echo "  $HANDLE: not checked by the user -- skipped (scripts/state.py to-check $NAME)"; continue ;; esac
  H="$DIR/$HANDLE"
  JSON="$H/posts.json"
  mkdir -p "$H/covers"
  echo
  echo "===== $HANDLE ====="
  # No creator is paid for twice: the same handle harvested under another app is copied.
  if [ ! -s "$JSON" ]; then
    for OTHER in "$(research_dir "$NAME")"/*/"$HANDLE"/posts.json; do
      [ -s "$OTHER" ] && [ "$OTHER" != "$JSON" ] || continue
      cp -R "$(dirname "$OTHER")/." "$H/"
      echo "  harvested already under $(basename "$(dirname "$(dirname "$OTHER")")"): copied, free"
      break
    done
  fi

  BEFORE=$([ -s "$JSON" ] && echo 1 || echo 0)
  monid_run apify /apidojo/tiktok-profile-scraper \
    "{\"usernames\":[\"$HANDLE\"],\"maxItems\":$MAX}" "$JSON" || { echo "  skipping $HANDLE"; continue; }
  [ "$BEFORE" = 0 ] && COUNT=$((COUNT + 1))

  # index.tsv is the join key for everything else: rank 1 is the newest post and is
  # covers/001.jpg. RULE 12 — the cover urls in posts.json expire, so they are pulled
  # now, in the same session as the metrics, not later.
  python3 - "$JSON" "$H" <<'PY'
import json, os, sys
src, h = sys.argv[1], sys.argv[2]
rows = json.load(open(src))
rows = [r for r in rows if isinstance(r, dict)]
rows.sort(key=lambda r: (r.get("uploadedAtFormatted") or ""), reverse=True)
with open(os.path.join(h, "index.tsv"), "w") as f, \
     open(os.path.join(h, "covers.tsv"), "w") as c:
    f.write("rank\tviews\tlikes\tcomments\tshares\tbookmarks\tdate\tphoto\tcaption\n")
    for i, r in enumerate(rows, 1):
        cap = (r.get("title") or "").replace("\n", " ").replace("\t", " ")[:200]
        photo = len(r.get("images") or []) > 0
        f.write("\t".join(str(x) for x in [
            i, r.get("views") or 0, r.get("likes") or 0, r.get("comments") or 0,
            r.get("shares") or 0, r.get("bookmarks") or 0,
            (r.get("uploadedAtFormatted") or "")[:10], "photo" if photo else "video", cap]) + "\n")
        cover = ((r.get("video") or {}).get("cover")) or ""
        if not cover and photo:
            cover = (r["images"][0] or {}).get("url") or ""
        # the video url is the fallback source for a cover when the cover CDN is blocked
        vurl = "" if photo else (((r.get("video") or {}).get("url")) or "")
        c.write(f"{i:03d}\t{cover}\t{vurl}\n")
print(f"  {len(rows)} posts -> index.tsv")
PY

  GOT=0; MISS=0; FRAMES=0
  while IFS=$'\t' read -r RANK URL VURL; do
    OUTJ="$H/covers/$RANK.jpg"
    [ -s "$OUTJ" ] && { GOT=$((GOT + 1)); continue; }
    if [ -n "$URL" ] && fetch_cdn "$URL" "$H/covers/$RANK.src" && \
       to_jpg "$H/covers/$RANK.src" "$OUTJ" 700; then
      GOT=$((GOT + 1))
    elif [ -n "${VURL:-}" ] && frame_from_video "$VURL" "$H/covers/$RANK.src" && \
         to_jpg "$H/covers/$RANK.src" "$OUTJ" 700; then
      # the cover host is blocked here but the video host is not: first frame instead
      GOT=$((GOT + 1)); FRAMES=$((FRAMES + 1))
    else
      MISS=$((MISS + 1))
    fi
    rm -f "$H/covers/$RANK.src"
  done < "$H/covers.tsv"
  echo "  covers: $GOT downloaded, $MISS missing"
  [ "$FRAMES" -gt 0 ] && echo "  ($FRAMES are first frames from the video, because the cover CDN did not answer)"
  if [ "$MISS" -gt 0 ] && [ -n "$DEAD_HOSTS" ]; then
    echo "  $MISS covers could not be fetched: this network blocks$DEAD_HOSTS."
    echo "  The paid data is in posts.json. Re-run this command on a VPN or another network"
    echo "  soon -- the urls expire (rule 12)."
  fi

  # The hook bank. A separate headless session per batch of 12 keeps the covers out of
  # the orchestrator's context — 50 images an account across 20 accounts does not fit.
  # `|| true` because an unmatched glob makes ls fail, and under `set -e` with pipefail
  # a failing pipeline inside an assignment kills the run mid-account, silently.
  TOTAL=$(ls "$H/covers"/*.jpg 2>/dev/null | wc -l | tr -d ' ' || true)
  # No claude CLI (Codex, Cursor, anything else): the job does not go away, it goes to
  # the agent running this script. Every missing batch is written to hooks.todo with
  # the exact instructions; the agent reads the covers itself and writes hooks-NN.md.
  HEADLESS=1; command -v claude >/dev/null 2>&1 || HEADLESS=0
  rm -f "$H/hooks.todo"
  [ "${TOTAL:-0}" -gt 0 ] || echo "  no covers to read"
  N=0; B=0
  while [ $((N * BATCH)) -lt "${TOTAL:-0}" ]; do
    N=$((N + 1))
    HB=$(printf '%s/hooks-%02d.md' "$H" "$N")
    [ -s "$HB" ] && continue
    FILES=$(ls "$H/covers"/*.jpg 2>/dev/null | sed -n "$(( (N-1)*BATCH + 1 )),$(( N*BATCH ))p" | tr '\n' ' ' || true)
    [ -n "$FILES" ] || break
    PROMPT="Read each of these cover images with the Read tool: $FILES

They are TikTok cover frames from @$HANDLE. The file number is the post rank; the metrics
for that rank are in $H/index.tsv (rank is column 1, views column 2).

Write $HB — nothing else, no commentary in your reply. It must contain one markdown table
with the columns: Post | Views | On-screen hook | Image | Same as previous.

Transcribe the on-screen hook VERBATIM: keep the original spelling, capitalisation, typos,
emoji and line breaks exactly as they appear. Do not translate, tidy or paraphrase. Write
'(no text)' when the cover has none and '(unreadable)' when you cannot make it out.
'Image' is one short clause describing what is pictured. 'Same as previous' is yes/no —
these accounts repost the same cover often and it matters.

End the file with an '## Observations' section: two or three sentences on what the hooks
of this batch have in common."
    if [ "$HEADLESS" = 1 ]; then
      echo "  reading batch $N ($HOOK_MODEL)"
      claude --model "$HOOK_MODEL" --allowedTools "Read,Write,Glob" -p "$PROMPT" >/dev/null 2>&1 \
        || echo "  batch $N failed — re-run to retry"
    else
      { echo "### batch $N -> $HB"; echo; echo "$PROMPT"; echo; } >> "$H/hooks.todo"
    fi
    [ -s "$HB" ] && B=$((B + 1))
  done
  if [ -s "$H/hooks.todo" ]; then
    echo "  claude CLI not found — $(grep -c '^### batch' "$H/hooks.todo") batch(es) for YOU to read:"
    echo "  $H/hooks.todo holds the instructions. Read the covers, write each hooks-NN.md,"
    echo "  then re-run this command: it rebuilds HOOKS.md and clears the todo."
  fi

  # One bank per account, rebuilt from the batches every time so it never half-exists.
  if ls "$H"/hooks-*.md >/dev/null 2>&1; then
    { echo "# @$HANDLE — hook bank"; echo;
      echo "Transcribed from covers/. Rank 1 is the newest post; metrics in index.tsv."; echo;
      cat "$H"/hooks-*.md; } > "$H/HOOKS.md"
    echo "  HOOKS.md: $(ls "$H"/hooks-*.md 2>/dev/null | wc -l | tr -d ' ' || true) batches"
  fi

  python3 "$STATE" handle-set "$NAME" "$APP" "$HANDLE" harvested yes >/dev/null
  VIEWS=$(python3 -c "
import json,sys
print(sum(r.get('views') or 0 for r in json.load(open(sys.argv[1])) if isinstance(r, dict)))" "$JSON")
  python3 "$STATE" handle-set "$NAME" "$APP" "$HANDLE" views "$VIEWS" >/dev/null
  echo "  total views: $VIEWS"
done

if [ "$COUNT" -gt 0 ]; then
  USD=$(python3 -c "print(f'{$COUNT * $MAX * $PER_RESULT:.4f}')")
  spend "$NAME" "$USD" "R3 harvest/$APP: $COUNT accounts x $MAX posts"
fi

[ -n "${HARVEST_PASS:-}" ] && exit 0   # a pass prints its own next step
echo
echo "next: scripts/deepen.sh $NAME $APP --rank"
