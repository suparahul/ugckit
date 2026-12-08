#!/usr/bin/env bash
# Stage R3: the harvest. Per creator the user confirmed (state.py checked):
#   1. the 10 most popular posts (apidojo profileSorting "popular": the most liked first).
#      The bar: at least one of them has 10k views or 1k likes (BAR_VIEWS, BAR_LIKES).
#      Below the bar the creator stops here: posts.json is those 10 posts, the Atlas shows
#      them marked "below the bar", and nothing else is downloaded.
#   2. above the bar, the 10 latest posts too (pinned posts left out). posts.json is the
#      union, up to 20 posts, and every cover is downloaded.
#   3. the promotional posts among them: the caption or a hashtag names the app (free),
#      or the cover does (one headless read of the covers, promo-covers.tsv). TRANSCRIPT=1
#      also asks the speech of the other video posts (scrapecreators, $0.00188 a video):
#      tested Dec 2026, it did not help -- promoters post music with on-screen text, and the
#      AI transcript was the song lyrics. Off by default.
#   4. the real content of every promotional post: video.mp4, or every slide of a
#      slideshow, in <handle>/<post-id>/ (scripts/lib/post-media.sh). Free.
# The on-screen hooks are not read here: that is scripts/hooks.sh, for the good performers.
#
# Usage: scripts/harvest.sh <project>                          every confirmed creator of every
#                                                              app, not harvested yet
#        scripts/harvest.sh <project> <app> [handle[,handle...]|--all]
#
# Cost, at the kit's $0.00045 a result (Monid lists $0.0003 in Dec 2026): 10 results
# ($0.0045) for a creator below the bar, 20 ($0.009) above it. About a cent a creator.
#
# A creator already harvested under another app is copied from there, not paid for again.
# Serial by design (RULE 13) and resumable at every step: a file on disk is not paid for or
# fetched again. Interrupt it whenever; re-run it to continue.
set -euo pipefail

[ $# -ge 1 ] || { echo "usage: $0 <project>  |  $0 <project> <app> [handle,...|--all]" >&2; exit 2; }
NAME=$1; APP=${2:-}
SCRIPTS="$(cd "$(dirname "$0")" && pwd)"
. "$SCRIPTS/monid.sh"
. "$SCRIPTS/lib/post-media.sh"
STATE="$SCRIPTS/state.py"
BAR_VIEWS=${BAR_VIEWS:-10000}
BAR_LIKES=${BAR_LIKES:-1000}
TRANSCRIPT=${TRANSCRIPT:-0}
PER_TRANSCRIPT=0.00188
POSTS=10

# ---------------------------------------------------------------- the whole project
if [ -z "$APP" ]; then
  PLAN=$(python3 - "$PROJ_ROOT/pipeline/state/pipeline.json" "$NAME" <<'PY'
import json, sys
p = (json.load(open(sys.argv[1])).get("projects") or {}).get(sys.argv[2])
if not p:
    sys.exit(f"unknown project '{sys.argv[2]}' -- run: scripts/state.py init {sys.argv[2]}")
unchecked = 0
for app, row in (p.get("research") or {}).get("apps", {}).items():
    hs = row.get("handles") or {}
    todo = [h for h, r in hs.items() if r.get("checked") == "yes" and r.get("harvested") != "yes"]
    unchecked += sum(1 for r in hs.values() if r.get("checked") != "yes" and r.get("harvested") != "yes")
    if todo:
        print(f"{app}\t{','.join(todo)}")
if unchecked:
    print(f"{unchecked} handles are not checked by the user yet and wait: scripts/state.py to-check {sys.argv[2]}", file=sys.stderr)
PY
)
  [ -n "$PLAN" ] || { echo "nothing to harvest: every confirmed creator is harvested" >&2; exit 0; }
  N=$(printf '%s\n' "$PLAN" | cut -f2 | tr ',' '\n' | grep -c . || true)
  echo "harvest: $N creators across $(printf '%s\n' "$PLAN" | grep -c . || true) apps"
  # One app after another, one creator at a time (RULE 13).
  while IFS=$'\t' read -r A HS; do
    HARVEST_PASS=1 "$0" "$NAME" "$A" "$HS" || echo "  $A: stopped -- re-run the same command to continue"
  done <<< "$PLAN"
  # No Atlas call: the live Atlas watches research/ and shows each file as it lands.
  echo
  python3 "$STATE" handles "$NAME" | awk -F'\t' '$4=="yes"' | cut -f1,2,3 | head -50
  echo
  echo "next: tell the user what each app's network shows in the Atlas, and ask which"
  echo "      creators to go deeper on (the deepen skill). The hooks: scripts/hooks.sh $NAME"
  exit 0
fi

# ---------------------------------------------------------------- one app
WHO=${3:---all}
DIR="$(research_dir "$NAME")/$APP"
python3 "$STATE" apps "$NAME" | cut -f1 | grep -qx "$APP" \
  || { echo "'$APP' is not in the app ledger -- run: scripts/state.py app $NAME $APP" >&2; exit 1; }

if [ "$WHO" = "--all" ]; then
  HANDLES=$(python3 "$STATE" handles "$NAME" "$APP" | cut -f1)
  [ -n "$HANDLES" ] || { echo "no handles in the ledger for $APP -- run the network skill first" >&2; exit 1; }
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

# The names a caption, a cover or a voice uses for the app: the ledger name, and the
# name and full name from app.json when the research wrote one.
TOKENS=$(python3 - "$APP" "$DIR/app.json" <<'PY'
import json, re, sys
names = [sys.argv[1]]
try:
    j = json.load(open(sys.argv[2]))
    names += [j.get("name") or "", j.get("fullName") or ""]
except Exception:
    pass
out = []
for n in names:
    t = re.sub(r"[^a-z0-9]", "", n.lower())
    if len(t) >= 3 and t not in out:
        out.append(t)
print(" ".join(out))
PY
)

RESULTS=0; TCALLS=0
rows_of() { json_rows "$1" 2>/dev/null || echo 0; }

for HANDLE in $HANDLES; do
  case " $CHECKED " in *" $HANDLE "*) ;; *)
    echo "  $HANDLE: not checked by the user -- skipped (scripts/state.py to-check $NAME)"; continue ;; esac
  H="$DIR/$HANDLE"
  mkdir -p "$H"
  echo
  echo "===== $HANDLE ====="
  if [ -s "$H/posts.json" ] && [ ! -s "$H/popular.json" ]; then
    echo "  harvested before the new harvest (posts.json, no popular.json): kept as it is."
    echo "  To harvest it again, move $H away first."
    continue
  fi
  # No creator is paid for twice: the same handle harvested under another app is copied.
  # The pulls and the covers are the creator's; the promo read is the app's, so it is redone.
  if [ ! -s "$H/popular.json" ]; then
    for OTHER in "$(research_dir "$NAME")"/*/"$HANDLE"/popular.json; do
      [ -s "$OTHER" ] && [ "$OTHER" != "$H/popular.json" ] || continue
      OD=$(dirname "$OTHER")
      for F in popular.json latest.json covers transcripts; do
        [ -e "$OD/$F" ] && cp -R "$OD/$F" "$H/"
      done
      echo "  harvested already under $(basename "$(dirname "$OD")"): pulls and covers copied, free"
      break
    done
  fi

  # 1. The 10 most popular posts, and the bar.
  BEFORE=$([ -s "$H/popular.json" ] && echo 1 || echo 0)
  monid_run apify /apidojo/tiktok-profile-scraper \
    "{\"usernames\":[\"$HANDLE\"],\"profileSorting\":\"popular\",\"maxPostsPerProfile\":$POSTS,\"maxItems\":$POSTS}" \
    "$H/popular.json" || { echo "  skipping $HANDLE"; continue; }
  [ "$BEFORE" = 0 ] && RESULTS=$((RESULTS + $(rows_of "$H/popular.json")))
  BAR=$(python3 - "$H/popular.json" "$BAR_VIEWS" "$BAR_LIKES" <<'PY'
import json, sys
rows = [r for r in json.load(open(sys.argv[1])) if isinstance(r, dict)]
v, l = int(sys.argv[2]), int(sys.argv[3])
best = max(rows, key=lambda r: r.get("views") or 0, default={})
ok = any((r.get("views") or 0) >= v or (r.get("likes") or 0) >= l for r in rows)
print("pass" if ok else "below", len(rows), best.get("views") or 0,
      max((r.get("likes") or 0 for r in rows), default=0))
PY
)
  read -r VERDICT NPOP TOPV TOPL <<< "$BAR"
  echo "  popular: $NPOP posts, best $TOPV views, $TOPL likes -> $VERDICT the bar"

  if [ "$VERDICT" = below ]; then
    # Shown in the Atlas with the numbers already paid for, marked below the bar. No
    # latest posts, no covers, no media.
    cp "$H/popular.json" "$H/posts.json"
    python3 "$STATE" handle-set "$NAME" "$APP" "$HANDLE" bar below >/dev/null
  else
    # 2. The 10 latest posts.
    BEFORE=$([ -s "$H/latest.json" ] && echo 1 || echo 0)
    monid_run apify /apidojo/tiktok-profile-scraper \
      "{\"usernames\":[\"$HANDLE\"],\"profileSorting\":\"latest\",\"excludePinnedPosts\":true,\"maxPostsPerProfile\":$POSTS,\"maxItems\":$POSTS}" \
      "$H/latest.json" || { echo "  latest posts failed -- re-run to continue"; continue; }
    [ "$BEFORE" = 0 ] && RESULTS=$((RESULTS + $(rows_of "$H/latest.json")))
    python3 "$STATE" handle-set "$NAME" "$APP" "$HANDLE" bar pass >/dev/null
  fi

  # posts.json is the union, newest first: rank 1 = covers/001.jpg, the Atlas's spine.
  # The caption check runs here too, because it is free.
  python3 - "$H" "$VERDICT" "$TOKENS" <<'PY'
import json, os, re, sys
h, verdict, tokens = sys.argv[1], sys.argv[2], sys.argv[3].split()
def load(name):
    p = os.path.join(h, name)
    return [r for r in json.load(open(p)) if isinstance(r, dict) and r.get("id")] if os.path.exists(p) else []
pop = load("popular.json")
lat = load("latest.json") if verdict == "pass" else []
src, rows = {}, {}
for tag, rs in (("popular", pop), ("latest", lat)):
    for r in rs:
        i = str(r["id"])
        src[i] = "both" if i in src and src[i] != tag else tag
        rows.setdefault(i, r)
rows = sorted(rows.values(), key=lambda r: r.get("uploadedAt") or 0, reverse=True)
json.dump(rows, open(os.path.join(h, "posts.json"), "w"))
def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())
with open(os.path.join(h, "index.tsv"), "w") as f, open(os.path.join(h, "covers.tsv"), "w") as c:
    f.write("rank\tid\tviews\tlikes\tcomments\tshares\tbookmarks\tdate\tkind\tfrom\tcaption_names_app\tcaption\n")
    for n, r in enumerate(rows, 1):
        photo = len(r.get("images") or []) > 0
        cap = (r.get("title") or "").replace("\n", " ").replace("\t", " ")
        text = norm(cap + " " + " ".join(x for x in (r.get("hashtags") or []) if isinstance(x, str)))
        hit = next((t for t in tokens if t in text), "")
        f.write("\t".join(str(x) for x in [
            n, r["id"], r.get("views") or 0, r.get("likes") or 0, r.get("comments") or 0,
            r.get("shares") or 0, r.get("bookmarks") or 0, (r.get("uploadedAtFormatted") or "")[:10],
            "photo" if photo else "video", src[str(r["id"])], hit, cap[:200]]) + "\n")
        cover = ((r.get("video") or {}).get("cover")) or ""
        if not cover and photo:
            cover = (r["images"][0] or {}).get("url") or ""
        vurl = "" if photo else (((r.get("video") or {}).get("url")) or "")
        c.write(f"{n:03d}\t{cover}\t{vurl}\n")
print(f"  {len(rows)} posts -> posts.json, index.tsv")
PY

  VIEWS=$(python3 -c "
import json,sys
print(sum(r.get('views') or 0 for r in json.load(open(sys.argv[1])) if isinstance(r, dict)))" "$H/posts.json")
  NPOSTS=$(rows_of "$H/posts.json")
  python3 "$STATE" handle-set "$NAME" "$APP" "$HANDLE" views "$VIEWS" >/dev/null
  python3 "$STATE" handle-set "$NAME" "$APP" "$HANDLE" posts "$NPOSTS" >/dev/null
  if [ "$VERDICT" = below ]; then
    python3 "$STATE" handle-set "$NAME" "$APP" "$HANDLE" harvested yes >/dev/null
    echo "  below the bar: kept in the Atlas with these $NPOSTS posts, nothing downloaded"
    continue
  fi

  # Covers, now: RULE 12, the urls expire.
  mkdir -p "$H/covers"
  GOT=0; MISS=0; FRAMES=0
  while IFS=$'\t' read -r RANK URL VURL; do
    OUTJ="$H/covers/$RANK.jpg"
    [ -s "$OUTJ" ] && { GOT=$((GOT + 1)); continue; }
    if [ -n "$URL" ] && fetch_cdn "$URL" "$H/covers/$RANK.src" && to_jpg "$H/covers/$RANK.src" "$OUTJ" 700; then
      GOT=$((GOT + 1))
    elif [ -n "${VURL:-}" ] && frame_from_video "$VURL" "$H/covers/$RANK.src" && to_jpg "$H/covers/$RANK.src" "$OUTJ" 700; then
      GOT=$((GOT + 1)); FRAMES=$((FRAMES + 1))   # the cover host is blocked here, the video host is not
    else
      MISS=$((MISS + 1))
    fi
    rm -f "$H/covers/$RANK.src"
  done < "$H/covers.tsv"
  echo "  covers: $GOT downloaded, $MISS missing"
  [ "$FRAMES" -gt 0 ] && echo "  ($FRAMES are first frames from the video, because the cover CDN did not answer)"
  if [ "$MISS" -gt 0 ] && [ -n "$DEAD_HOSTS" ]; then
    echo "  $MISS covers could not be fetched: this network blocks$DEAD_HOSTS. Re-run on a VPN or"
    echo "  another network soon -- the urls expire (rule 12)."
  fi

  # 3. The promotional posts. The cover read: one headless session for all of them, or,
  # with no claude CLI, promo.todo for the agent running this script.
  CR="$H/promo-covers.tsv"
  rm -f "$H/promo.todo"
  COVERS=$(ls "$H/covers"/*.jpg 2>/dev/null | tr '\n' ' ' || true)
  if [ ! -s "$CR" ] && [ -n "$COVERS" ]; then
    PROMPT="Read each of these cover images with the Read tool: $COVERS

They are TikTok cover frames from @$HANDLE, a creator who promotes the app '$APP'. The file
number is the post rank; the caption of each rank is in $H/index.tsv (rank is column 1).

Decide for each cover whether the post promotes $APP: the cover names $APP (any spelling),
shows its screen or icon, or points to 'the app' in the caption's context. Another app
named on the cover (Canva, CapCut, Pinterest...) is 'no'. A plain picture with nothing
about $APP is 'no'.

Write $CR -- nothing else, no commentary in your reply. One line per cover, tab separated,
no header: the rank as three digits, 'yes' or 'no', and the words or the thing on the
cover that decided it (verbatim words where there are any, else a short clause)."
    if command -v claude >/dev/null 2>&1; then
      echo "  reading the covers for promotions ($HOOK_MODEL)"
      claude --model "$HOOK_MODEL" --allowedTools "Read,Write,Glob" -p "$PROMPT" >/dev/null 2>&1 \
        || echo "  the cover read failed -- re-run to retry"
    else
      printf '%s\n' "$PROMPT" > "$H/promo.todo"
      echo "  claude CLI not found -- $H/promo.todo is yours: read the covers, write"
      echo "  promo-covers.tsv as it says, then re-run this command. The captions decide meanwhile."
    fi
  fi

  # TRANSCRIPT=1: the speech of every video post the caption and cover did not mark.
  if [ "$TRANSCRIPT" = 1 ]; then
    mkdir -p "$H/transcripts"
    ASK=$(python3 - "$H" <<'PY'
import csv, os, sys
h = sys.argv[1]
cov = {}
p = os.path.join(h, "promo-covers.tsv")
if os.path.exists(p):
    for line in open(p):
        x = line.rstrip("\n").split("\t")
        if len(x) >= 2:
            cov[x[0].strip().zfill(3)] = x[1].strip().lower()
for r in csv.DictReader(open(os.path.join(h, "index.tsv")), delimiter="\t"):
    if r["kind"] == "video" and not r["caption_names_app"] and cov.get(r["rank"].zfill(3)) != "yes":
        print(r["id"])
PY
)
    for ID in $ASK; do
      T="$H/transcripts/$ID.json"
      [ -s "$T" ] && continue
      if monid_try scrapecreators /tiktok/video-transcript \
           "{\"url\":\"https://www.tiktok.com/@$HANDLE/video/$ID\",\"use_ai_as_fallback\":\"true\",\"language\":\"en\"}" "$T"; then
        grep -q '"missing"' "$T" || TCALLS=$((TCALLS + 1))
      fi
    done
  fi

  # promo.tsv: every promotional post, and what showed it.
  PROMO=$(python3 - "$H" "$TOKENS" <<'PY'
import csv, json, os, re, sys
h, tokens = sys.argv[1], sys.argv[2].split()
norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
cov = {}
p = os.path.join(h, "promo-covers.tsv")
if os.path.exists(p):
    for line in open(p):
        x = line.rstrip("\n").split("\t")
        if len(x) >= 2:
            cov[x[0].strip().zfill(3)] = (x[1].strip().lower(), x[2].strip() if len(x) > 2 else "")
out = []
for r in csv.DictReader(open(os.path.join(h, "index.tsv")), delimiter="\t"):
    how, ev = [], []
    if r["caption_names_app"]:
        how.append("caption"); ev.append(r["caption"][:80])
    c = cov.get(r["rank"].zfill(3))
    if c and c[0] == "yes":
        how.append("cover"); ev.append(c[1])
    t = os.path.join(h, "transcripts", r["id"] + ".json")
    if os.path.exists(t):
        try:
            text = json.load(open(t)).get("transcript") or ""
        except Exception:
            text = ""
        if text and any(k in norm(text) for k in tokens):
            how.append("speech"); ev.append(text[:80])
    if how:
        out.append([r["rank"], r["id"], r["kind"], r["views"], r["likes"], "+".join(how), " | ".join(ev).replace("\t", " ")])
with open(os.path.join(h, "promo.tsv"), "w") as f:
    f.write("rank\tid\tkind\tviews\tlikes\tfound_by\tevidence\n")
    for o in out:
        f.write("\t".join(o) + "\n")
print(" ".join(o[1] for o in out))
PY
)
  NPROMO=$(printf '%s' "$PROMO" | wc -w | tr -d ' ')
  echo "  promotional posts: $NPROMO of $NPOSTS$([ -s "$CR" ] || echo ' (captions only, the covers are not read yet)')"

  # 4. The real content of each promotional post.
  for ID in $PROMO; do
    pull_post "$H/posts.json" "$H" "$ID" || true
  done

  python3 "$STATE" handle-set "$NAME" "$APP" "$HANDLE" promo "$NPROMO" >/dev/null
  python3 "$STATE" handle-set "$NAME" "$APP" "$HANDLE" harvested yes >/dev/null
  echo "  total views of these posts: $VIEWS"
done

if [ "$RESULTS" -gt 0 ] || [ "$TCALLS" -gt 0 ]; then
  USD=$(python3 -c "print(f'{$RESULTS * $PER_RESULT + $TCALLS * $PER_TRANSCRIPT:.4f}')")
  spend "$NAME" "$USD" "R3 harvest/$APP: $RESULTS posts, $TCALLS transcripts"
fi

[ -n "${HARVEST_PASS:-}" ] && exit 0   # the whole-project run prints its own next step
echo
echo "next: ask the user which creators to go deeper on (the deepen skill)"
