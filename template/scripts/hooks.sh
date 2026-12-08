#!/usr/bin/env bash
# The hook bank: the verbatim on-screen hook off the covers of the GOOD PERFORMERS only.
# A separate action after the harvest, not part of it. Costs no Monid: it reads the covers
# harvest.sh already downloaded.
#
# A good performer is a promotional post (promo.tsv) of a creator above the bar that
# clears the bar itself: at least 10k views or 1k likes (BAR_VIEWS, BAR_LIKES).
#
# Usage: scripts/hooks.sh <project> [app] [handle[,handle...]]
#
# Per creator, in research/<project>/<app>/<handle>/: hooks-NN.md, batches of twelve
# covers read by a headless session, and HOOKS.md, rebuilt from the batches. The Atlas
# joins them to the posts by rank (column 1) with the views as a checksum.
# Without a claude CLI, hooks.todo holds the batches for the agent to read itself.
set -euo pipefail

[ $# -ge 1 ] || { echo "usage: $0 <project> [app] [handle,...]" >&2; exit 2; }
NAME=$1; ONLY_APP=${2:-}; ONLY=${3:-}
SCRIPTS="$(cd "$(dirname "$0")" && pwd)"
. "$SCRIPTS/monid.sh"
BAR_VIEWS=${BAR_VIEWS:-10000}
BAR_LIKES=${BAR_LIKES:-1000}
BATCH=12
RDIR="$(research_dir "$NAME")"

LIST=$(python3 "$SCRIPTS/state.py" handles "$NAME" ${ONLY_APP:+"$ONLY_APP"} | awk -F'\t' '$4=="yes" {print $2"\t"$1}')
[ -n "$LIST" ] || { echo "nothing harvested yet -- run: scripts/harvest.sh $NAME" >&2; exit 1; }
HEADLESS=1; command -v claude >/dev/null 2>&1 || HEADLESS=0

while IFS=$'\t' read -r APP HANDLE; do
  [ -z "$ONLY" ] || case ",$ONLY," in *",$HANDLE,"*) ;; *) continue ;; esac
  H="$RDIR/$APP/$HANDLE"
  [ -s "$H/promo.tsv" ] || continue    # below the bar, or harvested before promo.tsv existed
  RANKS=$(python3 - "$H/promo.tsv" "$BAR_VIEWS" "$BAR_LIKES" <<'PY'
import csv, sys
v, l = int(sys.argv[2]), int(sys.argv[3])
for r in csv.DictReader(open(sys.argv[1]), delimiter="\t"):
    if int(r["views"] or 0) >= v or int(r["likes"] or 0) >= l:
        print(r["rank"].zfill(3))
PY
)
  echo
  echo "===== $APP / $HANDLE: $(printf '%s' "$RANKS" | grep -c . || true) good performers ====="
  [ -n "$RANKS" ] || continue
  # The set changes when a re-run of the harvest finds more promotions: read it again whole.
  if [ "$(cat "$H/hooks.ranks" 2>/dev/null || true)" != "$RANKS" ]; then
    rm -f "$H"/hooks-*.md "$H/HOOKS.md"
    printf '%s\n' "$RANKS" > "$H/hooks.ranks"
  fi
  FILESALL=""
  for R in $RANKS; do [ -s "$H/covers/$R.jpg" ] && FILESALL="$FILESALL $H/covers/$R.jpg"; done
  TOTAL=$(printf '%s\n' $FILESALL | grep -c . || true)
  [ "$TOTAL" -gt 0 ] || { echo "  no covers on disk for them -- re-run harvest.sh for $HANDLE"; continue; }
  rm -f "$H/hooks.todo"
  N=0
  while [ $((N * BATCH)) -lt "$TOTAL" ]; do
    N=$((N + 1))
    HB=$(printf '%s/hooks-%02d.md' "$H" "$N")
    [ -s "$HB" ] && continue
    FILES=$(printf '%s\n' $FILESALL | sed -n "$(( (N-1)*BATCH + 1 )),$(( N*BATCH ))p" | tr '\n' ' ')
    PROMPT="Read each of these cover images with the Read tool: $FILES

They are TikTok cover frames from @$HANDLE, its best promotional posts. The file number is
the post rank; the metrics for that rank are in $H/index.tsv (rank is column 1, views
column 3).

Write $HB -- nothing else, no commentary in your reply. It must contain one markdown table
with the columns: Post | Views | On-screen hook | Image | Same as previous.

Transcribe the on-screen hook VERBATIM: keep the original spelling, capitalisation, typos,
emoji and line breaks exactly as they appear. Do not translate, tidy or paraphrase. Write
'(no text)' when the cover has none and '(unreadable)' when you cannot make it out.
'Image' is one short clause describing what is pictured. 'Same as previous' is yes/no --
these accounts repost the same cover often and it matters.

End the file with an '## Observations' section: two or three sentences on what the hooks
of this batch have in common."
    if [ "$HEADLESS" = 1 ]; then
      echo "  reading batch $N ($HOOK_MODEL)"
      claude --model "$HOOK_MODEL" --allowedTools "Read,Write,Glob" -p "$PROMPT" >/dev/null 2>&1 \
        || echo "  batch $N failed -- re-run to retry"
    else
      { echo "### batch $N -> $HB"; echo; echo "$PROMPT"; echo; } >> "$H/hooks.todo"
    fi
  done
  if [ -s "$H/hooks.todo" ]; then
    echo "  claude CLI not found -- $(grep -c '^### batch' "$H/hooks.todo") batch(es) for YOU to read:"
    echo "  $H/hooks.todo holds the instructions. Write each hooks-NN.md, then re-run this command."
  fi
  if ls "$H"/hooks-*.md >/dev/null 2>&1; then
    { echo "# @$HANDLE -- hook bank (good performers)"; echo;
      echo "Transcribed from covers/ of the promotional posts that clear the bar. Metrics in index.tsv."; echo;
      cat "$H"/hooks-*.md; } > "$H/HOOKS.md"
    echo "  HOOKS.md: $(ls "$H"/hooks-*.md 2>/dev/null | wc -l | tr -d ' ' || true) batches"
  fi
done <<< "$LIST"

echo
echo "the live Atlas shows the hooks on the posts and in the hook threads as they land"
