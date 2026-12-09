#!/usr/bin/env bash
# Phase 4, the niche search (the `niche-search` skill): two TikTok doors per keyword,
# through Monid one call at a time, into apps/<slug>/niche/. TikTok only: the niche search
# has no Instagram door for now.
#
#   scripts/niche-search.sh <slug> "<keyword>" ["<keyword>" ...]
#       DOORS=photo,general   the default: the Photo tab door and the general search door.
#                        video (the apidojo keyword search) runs only when named.
#       PAGES            pages per keyword for every paged door (Photo tab, general). The
#                        default follows the user's cleanup: 1 page before
#                        apps/<slug>/niche/CLEANUP.md exists (a small first look, for the
#                        user's first marks), 5 pages once it exists (the niche-curate skill
#                        then cleans the results by those rules)
#       GENERAL_TIME=30  the general door's publish_time: 30 is the last month (0: no filter)
#       WINDOWS="THIS_MONTH LAST_THREE_MONTHS" MAXITEMS=100   the video door, when named
#
# The Photo tab door is TikHub fetch_search_photo ($0.0015 a page): slideshows only, full
# counts including saves, no sort and no date parameter (the tab is not recency-sorted, and
# most of it is older than 90 days). Page 0 has no search_id; every later page passes
# extra.logid from page 0. TikTok spell-corrects the keyword (query_correct_info on page 0);
# the corrected phrase is recorded. The general door is TikHub
# /api/v1/tiktok/app/v3/fetch_general_search_result ($0.0015 a page): sort_type 1 (most
# likes) and publish_time, both honoured on the server; count 20; the next page passes the
# previous page's cursor as offset; has_more false ends it. Pages overlap a little, so ids
# are de-duplicated. It returns mostly videos (a slideshow is aweme_type 150 with
# image_post_info).
#
# Writes searches/photo.<kw>.p<N>.json, searches/general.<kw>.p<N>.json (and
# searches/<kw>.<WINDOW>.json for the video door), the search log in NICHE.md, then runs
# scripts/niche-import.sh: the covers (covers/<postId>.jpg, fetched now because the urls expire)
# and the Atlas's niche index. Files that exist and parse are reused and cost nothing, so
# a killed run resumes.
set -euo pipefail

[ $# -ge 2 ] || { sed -n 2,15p "$0"; exit 2; }
SLUG=$1; shift
SCRIPTS="$(cd "$(dirname "$0")" && pwd)"
. "$SCRIPTS/monid.sh"
ROOT="$PROJ_ROOT"
NICHE="$ROOT/apps/$SLUG/niche"
mkdir -p "$NICHE/searches" "$NICHE/covers"
if [ -s "$NICHE/CLEANUP.md" ]; then DEPTH="full: CLEANUP.md exists"; PAGES="${PAGES:-5}"
else DEPTH="small: no CLEANUP.md yet"; PAGES="${PAGES:-1}"; fi
WINDOWS="${WINDOWS:-THIS_MONTH LAST_THREE_MONTHS}"; MAXITEMS="${MAXITEMS:-100}"; DOORS="${DOORS:-photo,general}"; GENERAL_TIME="${GENERAL_TIME:-30}"
PER_PAGE=0.0015
TODAY=$(date +%Y-%m-%d)
LOG="$NICHE/NICHE.md"
PHOTO_CALLS=0; GENERAL_CALLS=0; VIDEO_CALLS=0

# The search log: a row per call. NICHE.md is created with its head lines on the first run.
if [ ! -s "$LOG" ]; then
  cat > "$LOG" <<EOT
# The niche of $SLUG

Keywords:
Doors: Photo tab (TikHub fetch_search_photo), general (TikHub fetch_general_search_result)

## Search log

| Date | Door | Keyword | Page or window | Items | Unique ids | Corrected to | Cost |
|---|---|---|---|---|---|---|---|

## Notes

EOT
fi
logrow() { python3 - "$LOG" "$@" <<'PY'
import sys
log, row = sys.argv[1], "| " + " | ".join(sys.argv[2:]) + " |"
lines = open(log).read().split("\n")
# insert after the last table row of the search log
i = next(i for i, l in enumerate(lines) if l.startswith("## Search log"))
j = i + 1
while j < len(lines) and (lines[j].startswith("|") or not lines[j].strip()): j += 1
k = j - 1
while k > i and not lines[k].startswith("|"): k -= 1
lines.insert(k + 1, row)
open(log, "w").write("\n".join(lines))
PY
}
addkw() { python3 - "$LOG" "$1" <<'PY'
import re, sys
log, kw = sys.argv[1], sys.argv[2]
t = open(log).read()
m = re.search(r"^Keywords:(.*)$", t, re.M)
have = [k.strip() for k in (m.group(1) if m else "").split(",") if k.strip()]
if kw not in have: have.append(kw)
t = re.sub(r"^Keywords:.*$", "Keywords: " + ", ".join(have), t, count=1, flags=re.M)
open(log, "w").write(t)
PY
}

echo "depth: $PAGES page(s) a keyword and door ($DEPTH)"

for KW in "$@"; do
  KWSLUG=$(printf '%s' "$KW" | tr '[:upper:] ' '[:lower:]-' | tr -cd 'a-z0-9-')
  addkw "$KW"

  # ------------------------------------------------------------ the Photo tab door
  case ",$DOORS," in *,photo,*)
    echo "== $KW: Photo tab door, up to $PAGES pages =="
    SEARCH_ID=""; SEEN="$NICHE/searches/.photo.$KWSLUG.ids"; : > "$SEEN"
    for ((P=0; P<PAGES; P++)); do
      OUT="$NICHE/searches/photo.$KWSLUG.p$P.json"
      BEFORE=$([ -s "$OUT" ] && echo 1 || echo 0)
      if [ "$P" -gt 0 ] && [ -z "$SEARCH_ID" ]; then echo "  no search_id from page 0; stopping" >&2; break; fi
      INPUT="{\"keyword\":\"$KW\",\"count\":\"20\",\"offset\":\"$((P * 20))\"${SEARCH_ID:+,\"search_id\":\"$SEARCH_ID\"}}"
      monid_run tikhub /api/v1/tiktok/web/fetch_search_photo "$INPUT" "$OUT" || break
      [ "$BEFORE" = 0 ] && PHOTO_CALLS=$((PHOTO_CALLS + 1))
      # page facts: items, new ids, the search_id for the next page, the spell correction
      read -r ITEMS NEW SEARCH_ID CORR < <(python3 - "$OUT" "$SEEN" <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); seen = set(open(sys.argv[2]).read().split())
items = d.get("item_list") or []
ids = [str(i.get("id")) for i in items if i.get("id")]
new = [i for i in ids if i not in seen]
open(sys.argv[2], "a").write("".join(i + "\n" for i in new))
sid = (d.get("extra") or {}).get("logid") or ((d.get("log_pb") or {}).get("impr_id")) or ""
qc = d.get("query_correct_info") or {}
corr = (qc.get("corrected_query") or "").replace(" ", "_") if qc.get("correct_level") else ""
print(len(items), len(new), sid or "-", corr or "-")
PY
)
      CORRTXT=""; [ "$CORR" = "-" ] || CORRTXT=$(printf '%s' "$CORR" | tr '_' ' ')
      echo "  page $P: $ITEMS items, $NEW new${CORRTXT:+, corrected to \"$CORRTXT\"}"
      [ "$BEFORE" = 0 ] && logrow "$TODAY" "photo" "$KW" "p$P" "$ITEMS" "$NEW" "$CORRTXT" "\$$PER_PAGE"
      [ "$SEARCH_ID" = "-" ] && SEARCH_ID=""
      true
      if [ "$ITEMS" -lt 20 ] || [ "$NEW" -eq 0 ]; then echo "  the tab is exhausted for this keyword"; break; fi
    done
    rm -f "$SEEN"
    ;;
  esac

  # ------------------------------------------------------------ the general search door
  case ",$DOORS," in *,general,*)
    echo "== $KW: general search door (most likes, publish_time $GENERAL_TIME, up to $PAGES pages) =="
    OFFSET=0; SEEN="$NICHE/searches/.general.$KWSLUG.ids"; : > "$SEEN"
    for ((P=0; P<PAGES; P++)); do
      OUT="$NICHE/searches/general.$KWSLUG.p$P.json"
      BEFORE=$([ -s "$OUT" ] && echo 1 || echo 0)
      monid_run tikhub /api/v1/tiktok/app/v3/fetch_general_search_result \
        "{\"keyword\":\"$KW\",\"sort_type\":1,\"publish_time\":$GENERAL_TIME,\"count\":20,\"offset\":$OFFSET}" "$OUT" || break
      [ "$BEFORE" = 0 ] && GENERAL_CALLS=$((GENERAL_CALLS + 1))
      # page facts: posts, new ids, the next offset (the returned cursor), has_more
      read -r ITEMS NEW NEXT MORE < <(python3 - "$OUT" "$SEEN" <<'PY'
import json, sys
d = json.loads(open(sys.argv[1], encoding="utf-8").read(), strict=False); seen = set(open(sys.argv[2]).read().split())
ids = [str(a["aweme_id"]) for a in ((x or {}).get("aweme_info") for x in d.get("data") or []) if a and a.get("aweme_id")]
new = [i for i in ids if i not in seen]
open(sys.argv[2], "a").write("".join(i + "\n" for i in new))
print(len(ids), len(new), d.get("cursor") or 0, 1 if d.get("has_more") else 0)
PY
)
      echo "  page $P (offset $OFFSET): $ITEMS posts, $NEW new"
      [ "$BEFORE" = 0 ] && logrow "$TODAY" "general" "$KW" "p$P (offset $OFFSET)" "$ITEMS" "$NEW" "" "\$$PER_PAGE"
      true
      if [ "$MORE" = 0 ] || [ "$ITEMS" -eq 0 ]; then echo "  has_more is false: the search is done for this keyword"; break; fi
      OFFSET=$NEXT
    done
    rm -f "$SEEN"
    ;;
  esac

  # ------------------------------------------------------------ the video door (only when named)
  case ",$DOORS," in *,video,*)
    for RANGE in $WINDOWS; do
      OUT="$NICHE/searches/$KWSLUG.$RANGE.json"
      echo "== $KW: video door ($RANGE, up to $MAXITEMS) =="
      BEFORE=$([ -s "$OUT" ] && echo 1 || echo 0)
      monid_run apify /apidojo/tiktok-scraper \
        "{\"keywords\":[\"$KW\"],\"sortType\":\"MOST_LIKED\",\"dateRange\":\"$RANGE\",\"maxItems\":$MAXITEMS}" "$OUT" || continue
      N=$(json_rows "$OUT")
      if [ "$BEFORE" = 0 ]; then VIDEO_CALLS=$((VIDEO_CALLS + 1)); logrow "$TODAY" "video" "$KW" "$RANGE" "$N" "$N" "" "\$$(python3 -c "print(f'{$N * $PER_RESULT:.4f}')")"; fi
      echo "  $N results"
    done
    ;;
  esac

done

# ------------------------------------------------------------ spend
USD=$(python3 -c "print(f'{($PHOTO_CALLS + $GENERAL_CALLS) * $PER_PAGE + $VIDEO_CALLS * $MAXITEMS * $PER_RESULT:.4f}')")
if [ "$PHOTO_CALLS" -gt 0 ] || [ "$GENERAL_CALLS" -gt 0 ] || [ "$VIDEO_CALLS" -gt 0 ]; then spend "$SLUG" "$USD" "niche search: $PHOTO_CALLS Photo tab pages, $GENERAL_CALLS general search pages, $VIDEO_CALLS video searches (at maxItems)"; fi

# ------------------------------------------------------------ covers, now, before the urls die; the index
"$SCRIPTS/niche-import.sh" "$SLUG" || echo "  covers or the index did not finish: run scripts/niche-import.sh $SLUG again, soon (the urls expire)" >&2
echo
echo "next: the spread is on http://localhost:3210/app/$SLUG/niche. The Photo tab is not recency-sorted:"
echo "      what wins now comes from the scroll. Run the niche-hunt skill."
