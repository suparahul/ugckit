#!/usr/bin/env bash
# Stage R2: for one app, find the handles that really promote it.
#
#   scripts/network.sh <project> <app> [<keyword|url> ...]     search; write candidates.tsv
#   scripts/network.sh <project> <app> --free                  only R1's creators: free, no Monid
#   scripts/network.sh <project> <app> --comments <post-url> [...]   read the comments of posts
#
# R2 starts only on an app the user confirmed in chat (state.py apps-confirmed): the app
# list is theirs to approve before anything is spent on it.
#
# --free writes candidates.tsv from R1's searches alone, with no call and no key. Run it
# for every confirmed app when R2 starts: the Atlas's flat view (/atlas?app=<project>)
# lists every creator found at once, before the first R2 search.
#
# It starts from the creators R1 already found: every post in R1's searches that names
# the app is read first, for free. The searches only find more:
#   - the post search, per keyword, over the last six months and the last month (TikHub's
#     video search, 40 posts in 2-3 pages of 20 at $0.001 a page; ScrapeCreators, then
#     apidojo, when it keeps failing: monid.sh post_search); a keyword R1 already searched
#     is copied
#   - the slideshow search, per keyword (the Photo tab, $0.0015 a page of 20, paged on to
#     PHOTO_PAGES pages, 500 posts, or until the tab has no more: at most $0.0375 a keyword,
#     usually 1-2 cents; anyapi's photo search when the tab keeps failing; R1's pages are
#     copied free; PHOTO=0 skips it)
#   - the account search on the app's name (the first keyword; ACCOUNT_QUERY to change
#     it), $0.000556 for up to 20 accounts (everyinfra; anyapi, then ScrapeCreators, as
#     fallbacks): the handle and display name are the proof
#   - the bio of each account found, and of the biggest handles with no other evidence
#     (BIOS, 30), $0.00015 each (litescrape; crawl4ai, then anyapi, as fallbacks), cached
#     for every app so no bio is read twice
# The bill is the real cost Monid reports for each run.
# With no keyword, only R1's creators, the account search and the bios run.
#
# Keywords are the app's name in its variants, the name first. An argument that starts
# with https:// is a TikTok page -- a hashtag page, or the app's sound page, which lists
# every post that used it, named or not. $0.00045 a result.
#
# --comments is for the hidden promoters: the app is on the screen but not in the
# caption, and the comments ask "what app is this". It reads the top comments of the
# posts you name and prints the ones that mention an app or ask for one. A different
# endpoint, billed per call: $0.00375 a post, whatever the count.
set -euo pipefail

[ $# -ge 2 ] || { echo "usage: $0 <project> <app> [<keyword|url> ...]  |  --comments <post-url> [...]" >&2; exit 2; }
NAME=$1; APP=$2; shift 2

. "$(cd "$(dirname "$0")" && pwd)/monid.sh"
DIR="$(research_dir "$NAME")/$APP"
STATE="$(cd "$(dirname "$0")" && pwd)/state.py"
python3 "$STATE" apps "$NAME" | cut -f1 | grep -qx "$APP" \
  || { echo "'$APP' is not in the app ledger -- run: scripts/state.py app $NAME $APP" >&2; exit 1; }
python3 "$STATE" confirmed-apps "$NAME" | grep -qx "$APP" \
  || { echo "'$APP' is not confirmed yet -- send the user the app list, and on their yes: scripts/state.py apps-confirmed $NAME" >&2; exit 1; }
MAXITEMS="${MAXITEMS:-40}"
CALLS=0
FREE=0
if [ "${1:-}" = "--free" ]; then FREE=1; shift; fi

# ---------------------------------------------------------------- comments
if [ "${1:-}" = "--comments" ]; then
  shift
  mkdir -p "$DIR/comments"
  export MAXC="${MAXC:-40}"
  monid_cost_reset
  for URL in "$@"; do
    ID=$(printf '%s' "$URL" | sed -E 's#.*/(video|photo)/([0-9]+).*#\2#')
    OUT="$DIR/comments/$ID.json"
    echo "== comments of $ID =="
    BEFORE=$([ -s "$OUT" ] && echo 1 || echo 0)
    # The comment chain, scraptik first (MAXC comments with the replies), then TikHub,
    # ScrapeCreators and AnyAPI (monid.sh comments_read). One shape whatever answered.
    COMMENTS_FIRST=scraptik comments_read "$URL" "$OUT" || continue
    [ "$BEFORE" = 0 ] && CALLS=$((CALLS + 1))
    AUTHOR=$(printf '%s' "$URL" | sed -nE 's#.*/@([^/]+)/.*#\1#p')
    python3 - "$OUT" "$APP" "$AUTHOR" <<'PY'
import json, re, sys
raw = json.load(open(sys.argv[1]))
app, author = sys.argv[2].lower(), sys.argv[3].lower()
pages = raw if isinstance(raw, list) else [raw]
rows = []
for pg in pages:
    for c in (pg.get("comments") or []) if isinstance(pg, dict) else []:
        rows.append((c, False))
        for r in c.get("reply_comment") or []:
            rows.append((r, True))
ask = re.compile(r"\b(what|which|wat|whats|name|called|link)\b.{0,40}(\bapp\b|\?)|\bapp\b.{0,20}\?", re.I)
hits = []
for c, is_reply in rows:
    t = (c.get("text") or "").replace("\n", " ").strip()
    u = ((c.get("user") or {}).get("unique_id") or "").lower()
    tag = []
    if app and app in re.sub(r"[^a-z0-9]", "", t.lower()): tag.append("NAMES-APP")
    if ask.search(t): tag.append("asks")
    if author and u == author: tag.append("AUTHOR-REPLY" if is_reply else "AUTHOR")
    # A like from the author is only a signal on a comment that is already about the app.
    if tag and c.get("is_author_digged"): tag.append("author-liked")
    if tag:
        hits.append((c.get("digg_count") or 0, " ".join(tag), u, ("  > " if is_reply else "") + t[:110]))
total = pages[0].get("total") if pages and isinstance(pages[0], dict) else ""
print(f"  {len(rows)} comments read of {total}, {len(hits)} of interest")
for likes, tag, u, t in sorted(hits, key=lambda h: -h[0])[:20]:
    print(f"  {likes:>6} {tag:<26} @{u:<22} {t}")
PY
  done
  if [ "$CALLS" -gt 0 ]; then
    spend "$NAME" "$(monid_cost_total)" "R2 network/$APP: comments of $CALLS posts (the cost Monid billed)"
  fi
  exit 0
fi

# ---------------------------------------------------------------- searches
# Step 1 is free: the creators R1 already found. candidates.tsv starts from every post in
# research/<project>/searches/ (R1) that names this app (caption, hashtag, handle, display
# name, sound or bio), with the source "r1". The searches below only find more.
#
# A keyword R1 already searched is not searched again: its file is copied from R1 (free).
# A TikTok page (a hashtag or sound page) is read by apidojo, the one endpoint that takes a
# page url; a keyword goes through the post search's fallback chain.
# Every post search runs over $POST_WINDOWS (no all-time search); the slideshow search
# (the Photo tab, paged deep: monid.sh photo_search) runs beside it, once per keyword.
R1="$(research_dir "$NAME")/searches"
mkdir -p "$DIR/searches/accounts" "$R1/profiles"
monid_cost_reset
PHOTO="${PHOTO:-1}"
PHOTO_CALLS=0; ACCOUNT_CALLS=0; BIO_CALLS=0
from_r1() {  # <file name>: copy R1's file of the same search, if it has one
  if [ ! -s "$DIR/searches/$1" ] && [ -s "$R1/$1" ] && json_rows "$R1/$1" >/dev/null; then
    cp "$R1/$1" "$DIR/searches/$1"; echo "  R1 already searched this: copied, free"
  fi
}
FIRST_KW=""
for KW in "$@"; do
  case "$KW" in
    https://*) SLUG=$(printf '%s' "$KW" | sed -E 's#https?://[^/]+/##' | tr '[:upper:]/?=&' '[:lower:]----' | tr -cd 'a-z0-9-' | cut -c1-60)
               INPUT="{\"startUrls\":[\"$KW\"],\"maxItems\":$MAXITEMS}"
               RANGES="PAGE" ;;
    *)         SLUG=$(printf '%s' "$KW" | tr '[:upper:] ' '[:lower:]-' | tr -cd 'a-z0-9-')
               RANGES="$POST_WINDOWS"
               [ -n "$FIRST_KW" ] || FIRST_KW=$KW ;;
  esac
  for RANGE in $RANGES; do
    OUT="$DIR/searches/$SLUG.$RANGE.json"
    echo "== $KW ($RANGE) =="
    [ "$RANGE" = PAGE ] || from_r1 "$SLUG.$RANGE.json"
    BEFORE=$([ -s "$OUT" ] && echo 1 || echo 0)
    RC=0
    if [ "$RANGE" = PAGE ]; then
      PH=$(printf '%s' "$KW" | sed -nE 's#^https?://[^/]*tiktok\.com/@([A-Za-z0-9._]+)/?(\?.*)?$#\1#p')
      # A profile page goes through the creator-posts chain (apidojo first, as before,
      # then TikHub, then ScrapeCreators); any other page is one apidojo call.
      if [ -n "$PH" ]; then UP_VIA=url user_posts "$PH" latest "$MAXITEMS" "$OUT" || RC=$?
      else monid_run apify /apidojo/tiktok-scraper "$INPUT" "$OUT" || RC=$?; fi
    else post_search "$KW" "$RANGE" "$OUT" || RC=$?; fi
    [ "$RC" = 3 ] && exit 3
    [ "$BEFORE" = 0 ] && [ -s "$OUT" ] && CALLS=$((CALLS + 1))
  done
  if [ "$RANGES" != PAGE ] && [ "$PHOTO" != 0 ]; then
    echo "== $KW (slideshows, up to $PHOTO_PAGES pages) =="
    photo_search "$KW" "$DIR/searches" "$SLUG" "$R1" || true
  fi
done

# The account search: the app's name (the first keyword; the app's ledger name with no
# keyword), up to 20 accounts as TikTok search ranks them. It matches the handle and the
# display name, not the bio (tested Dec 2026): the bio is read below.
QUERY=${ACCOUNT_QUERY:-${FIRST_KW:-$(printf '%s' "$APP" | tr '-' ' ')}}
QSLUG=$(printf '%s' "$QUERY" | tr '[:upper:] ' '[:lower:]-' | tr -cd 'a-z0-9-')
OUT="$DIR/searches/accounts/$QSLUG.json"
if [ "$FREE" = 0 ]; then
  echo "== accounts named \"$QUERY\" =="
  BEFORE=$([ -s "$OUT" ] && echo 1 || echo 0)
  account_search "$QUERY" "$OUT" || true
  [ "$BEFORE" = 0 ] && [ -s "$OUT" ] && ACCOUNT_CALLS=1
fi

# candidates.tsv: one row per handle, with the evidence columns the decision needs.
#   names_app   the caption or a hashtag contains the app's name, in how many posts
#   in_handle   the handle or the display name contains it
#   in_sound    the post's sound is the app's own original sound
#   in_bio      the bio names the app (from a slideshow post, or a profile read below)
#   slideshows  how many of its posts found are slideshows
#   source      where the handle came from: r1 (R1's searches), r2 (these searches),
#               account (the account search); several when several found it
# A row with no evidence anywhere is a candidate for `reject`, or for --comments if the
# post is big enough to matter.
build() {  # <mode>: tsv writes candidates.tsv; need prints the handles whose bio is unread
  python3 - "$DIR" "$APP" "$R1" "$SCRIPTS_DIR" "$1" "${BIOS:-30}" <<'PY'
import glob, json, os, re, sys
d, app, r1, scripts, mode, bios = sys.argv[1:7]
sys.path.insert(0, scripts)
from research_rows import rows as read_rows
tok = re.sub(r"[^a-z0-9]", "", app.lower())
def has(s):
    if isinstance(s, dict): s = s.get("name")
    return bool(tok) and tok in re.sub(r"[^a-z0-9]", "", (s or "").lower())
def bio_of(h):
    f = os.path.join(r1, "profiles", f"{h}.json")
    if not os.path.exists(f): return None
    try: t = open(f, encoding="utf-8").read(); j = json.loads(t, strict=False)
    except Exception: return None
    if j.get("missing"): return ""
    m = re.search(r'"signature"\s*:\s*("(?:[^"\\]|\\.)*")', t)
    return json.loads(m.group(1)) if m else ""
H = {}
def entry(u, name, followers, src):
    e = H.setdefault(u, {"name": name or "", "followers": followers or "", "posts": 0, "names": 0,
                         "sound": 0, "slides": 0, "bio": None, "best": None, "ids": set(), "src": set(), "videos": None})
    e["src"].add(src)
    if not e["name"] and name: e["name"] = name
    if not e["followers"] and followers: e["followers"] = followers
    return e
def add(r, src):
    ch = r.get("channel") or {}
    u = ch.get("username") or ""
    if not u: return
    e = entry(u, ch.get("name"), ch.get("followers"), src)
    if ch.get("bio"): e["bio"] = ch["bio"]
    if r.get("id") in e["ids"]: return
    e["ids"].add(r.get("id")); e["posts"] += 1
    if r.get("slideshow"): e["slides"] += 1
    if has(r.get("title")) or any(has(h) for h in r.get("hashtags") or []): e["names"] += 1
    song = r.get("song") or {}
    if has(song.get("title")) or has(song.get("artist")): e["sound"] += 1
    if e["best"] is None or (r.get("views") or 0) > (e["best"].get("views") or 0): e["best"] = r
# R1: only the posts that name the app, and every post of a creator whose handle, name or bio does
for f in sorted(glob.glob(os.path.join(r1, "*.json"))):
    for r in read_rows(f):
        ch = r.get("channel") or {}
        if (has(r.get("title")) or any(has(h) for h in r.get("hashtags") or []) or has(ch.get("username"))
                or has(ch.get("name")) or has(ch.get("bio")) or has((r.get("song") or {}).get("title"))):
            add(r, "r1")
for f in sorted(glob.glob(os.path.join(d, "searches", "*.json"))):
    for r in read_rows(f):
        add(r, "r2")
for f in sorted(glob.glob(os.path.join(d, "searches", "accounts", "*.json"))):
    try: res = json.load(open(f)).get("results") or []
    except Exception: res = []
    for a in res:
        u = a.get("username") or ""
        if not u: continue
        e = entry(u, a.get("display_name"), a.get("follower_count"), "account")
        e["videos"] = a.get("video_count")
        if a.get("bio"): e["bio"] = a["bio"]   # the account search's fallbacks give the bio
for u, e in H.items():
    if e["bio"] is None: e["bio"] = bio_of(u)
def evidence(u, e):
    return e["names"] or e["sound"] or has(u) or has(e["name"]) or has(e["bio"])
if mode == "need":
    # the bios worth one cheap read: accounts the search found (with posts), then the
    # biggest handles with no evidence yet -- a creator whose posts hide the app often says it in the bio
    need = [u for u, e in H.items() if e["bio"] is None and "account" in e["src"] and e["videos"] != 0 and not evidence(u, e)]
    rest = sorted((u for u, e in H.items() if e["bio"] is None and u not in need and not evidence(u, e)),
                  key=lambda u: -((H[u]["best"] or {}).get("views") or 0))
    print("\n".join((need + rest)[:int(bios)]))
    sys.exit(0)
out = os.path.join(d, "candidates.tsv")
def views(e): return (e["best"] or {}).get("views") or 0
with open(out, "w") as fh:
    fh.write("handle\tname\tfollowers\tposts\tnames_app\tin_handle\tin_sound\tin_bio\tslideshows\tsource\tbest_views\tbest_url\tprofile\tbio\tcaption\n")
    for u, e in sorted(H.items(), key=lambda kv: (-bool(evidence(*kv)), -views(kv[1]))):
        b = e["best"] or {}
        cap = (b.get("title") or "").replace("\n", " ").replace("\t", " ")[:160]
        bio = (e["bio"] or "").replace("\n", " ").replace("\t", " ")[:160]
        fh.write("\t".join(str(x) for x in [
            u, (e["name"] or "").replace("\t", " "), e["followers"], e["posts"], e["names"],
            "yes" if has(u) or has(e["name"]) else "no", e["sound"],
            "?" if e["bio"] is None else ("yes" if has(e["bio"]) else "no"), e["slides"],
            ",".join(sorted(e["src"])), views(e), b.get("postPage") or "",
            f"https://www.tiktok.com/@{u}", bio, cap]) + "\n")
yes = sum(1 for u, e in H.items() if evidence(u, e))
r1n = sum(1 for e in H.values() if "r1" in e["src"])
print(f"{len(H)} handles -> {out}  ({r1n} carried over from R1)")
print(f"{yes} carry the app's name in a caption, hashtag, handle, display name, sound or bio; {len(H) - yes} do not")
PY
}
SCRIPTS_DIR="$(cd "$(dirname "$0")" && pwd)"

# The bios: one cheap profile read each (litescrape, $0.00015; a missing account is
# free; crawl4ai, then anyapi, when it fails: monid.sh profile_lookup), cached in
# research/<project>/searches/profiles/ for every app, so no bio is paid for twice. BIOS
# caps the reads per run (30).
NEED=$([ "$FREE" = 1 ] || build need)
if [ -n "$NEED" ]; then
  echo
  echo "== bios: $(printf '%s\n' "$NEED" | grep -c .) to read =="
  for H in $NEED; do
    P="$R1/profiles/$H.json"
    BEFORE=$([ -s "$P" ] && echo 1 || echo 0)
    profile_lookup "$H" "$P" || { echo "  @$H: no answer, skipped"; continue; }
    [ "$BEFORE" = 0 ] && ! grep -q '"missing"' "$P" && BIO_CALLS=$((BIO_CALLS + 1))
  done
fi

echo
echo "== candidates =="
build tsv

USD=$(monid_cost_total)
if python3 -c "import sys; sys.exit(0 if $USD > 0 else 1)"; then
  spend "$NAME" "$USD" "R2 network/$APP: $CALLS post searches of $MAXITEMS posts, $PHOTO_CALLS slideshow pages, $ACCOUNT_CALLS account search, $BIO_CALLS bios (the cost Monid billed)"
fi

echo
echo "next: read $DIR/candidates.tsv. Evidence in, no evidence out:"
echo "      scripts/state.py handle $NAME $APP <handle> \"<the evidence>\""
echo "      scripts/state.py reject $NAME <handle> \"<why>\""
echo "      a big post with no name anywhere: scripts/network.sh $NAME $APP --comments <best_url>"
echo "      then the user's check, before any harvest: scripts/state.py to-check $NAME"
echo "      the harvest bill: about \$0.009 a checked creator (20 posts x \$0.00045), half below the bar (10k views or 100 likes)"
