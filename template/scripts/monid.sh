#!/usr/bin/env bash
# Shared plumbing for the research stages (R1-R4). Layout: research/<project>/<app>/<handle>/. Sourced, not run.
#
# Every guard in here exists because its absence cost money or left a silent empty
# folder. See AGENTS.md rules 10-14. Do not route around them.
#
#   monid_run <provider> <endpoint> <input-json> <outfile> [query]
#   post_search <keyword> <window> <outfile>        a fallback chain (below)
#   photo_search <keyword> <dir> <slug> [from]      a fallback chain
#   general_page <keyword> <publish-time> <offset> <outfile>   a fallback chain
#   account_search <query> <outfile>                a fallback chain
#   profile_lookup <handle> <outfile>               a fallback chain
#   user_posts <handle> <popular|latest> <n> <outfile>   a fallback chain (harvest, niche-fetch)
#   post_detail <post-url> <outfile>                a fallback chain (one post, fresh media links)
#   comments_read <post-url> <outfile>              a fallback chain
#   hashtag_info <tag> <outfile>                    a fallback chain (hashtag-pool.sh)
#   monid_cost_reset, monid_cost_total              the real cost of the calls made
#   fetch_cdn <url> <outfile>
#   verify_video <file>
#   to_jpg <src> <dst> [max-width]
#   spend <project> <usd> <what>
#   research_dir <project>

# The apify TikTok endpoints (apidojo) bill per result. Listed at $0.00045 (Sep 2026); the
# runs of Dec 2026 were billed $0.0003. The harvest, niche-fetch and the post search's last
# fallback use them.
PER_RESULT=0.00045
# The searches of R1, R2 and the niche search, chosen from a comparison of eight TikTok
# search endpoints on 9 Dec 2026. Each runs through a fallback chain: when an endpoint
# keeps failing (an error page after its retries) or finds nothing, the next one answers
# that call. Each chain writes one row format (search_norm.py), so every reader reads
# every endpoint the same way. The bill is the real cost Monid reports for each run.
#   the post search, per keyword over two windows (the last six months, the last month; no
#   all-time search), 40 posts (MAXITEMS):
#     1. tikhub /api/v1/tiktok/app/v3/fetch_video_search_result, $0.001 a page of 20, most
#        liked first, the window on the server: 2-3 pages, about $0.002-0.003 a window
#     2. scrapecreators /tiktok/search-keyword, $0.00188 a page of 30: 2 pages, $0.0038
#     3. apify /apidojo/tiktok-scraper, per result: 40 results, $0.012-0.018
#   the slideshow search is the Photo tab (TikHub fetch_search_photo, 20 slideshows a
#   page, no date filter: the window is applied when the rows are read, research_rows.py).
#   Listed at $0.001 a call; the kit counts $0.0015 for the cap. It pages on to PHOTO_PAGES
#   pages, 25 by default: 500 posts, at most $0.0375 a keyword. It stops early when has_more
#   is 0. Measured Dec 2026, the tab is shallow: "cat care app" ended after 3 pages, "cat
#   care" after 6. So a keyword is usually 1-2 cents. Fallback: anyapi /tiktok.search_photos
#   (about 30 a page, at most $0.0018). The Top tab (scrapecreators search-top) is not one:
#   it held 4 slideshows in 195 posts.
#   Slideshows older than twelve months are dropped (research_rows.PHOTO_MAX_AGE_DAYS).
#   the account search: everyinfra /tiktok/user_search ($0.000556 a call, up to 20
#   accounts), then anyapi /tiktok.search_users (at most $0.0006), then scrapecreators
#   /tiktok/search-users ($0.00188). It matches handles and display names, not bios.
#   a bio: litescrape /tiktok/profile ($0.00015 a call; a missing account is free), then
#   crawl4ai /tiktok/profile ($0.00025), then anyapi /tiktok.profile (at most $0.0003).
#   a creator's posts (the harvest, niche-fetch's profiles): apify apidojo (per result),
#   then tikhub fetch_user_post_videos ($0.001) and scrapecreators /tiktok/profile-videos
#   ($0.00188); for the popular posts ScrapeCreators comes before TikHub, which cannot sort.
#   one post by its link, and fresh media links: litescrape /tiktok/video ($0.00015), then
#   scrapecreators /tiktok/video ($0.00188).
#   the comments of a post: tikhub fetch_video_comments ($0.0015 in the kit's figures,
#   billed $0.001), then scrapecreators /tiktok/video-comments ($0.00188), then anyapi
#   /tiktok.video_comments (at most $0.0006); R2 puts apify scraptik ($0.00375) first.
#   a hashtag's size: tikhub fetch_hashtag_search_result, then mrscraper /tiktok/hashtag
#   ($0.001).
#   The wallet counts as empty below one cent (_wallet_empty).
POST_WINDOWS="LAST_SIX_MONTHS THIS_MONTH"
PER_PHOTO_PAGE=0.0015
PHOTO_PAGES="${PHOTO_PAGES:-25}"
PER_ACCOUNT_SEARCH=0.000556
PER_PROFILE=0.00015
HOOK_MODEL="${HOOK_MODEL:-claude-haiku-4-5-20251001}"

PROJ_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCK="$PROJ_ROOT/research/.monid.lock"

# Prints the row count and returns 0 only if the file is real JSON. python3, not jq:
# python3 is already a hard dependency and jq is not.
json_rows() {
  python3 -c "
import json,sys
try:
    d = json.loads(open(sys.argv[1], encoding='utf-8').read(), strict=False)  # Instagram captions carry raw control characters
except Exception:
    sys.exit(1)
print(len(d) if isinstance(d, (list, dict)) else 1)
" "$1" 2>/dev/null
}

research_dir() {
  local d="$PROJ_ROOT/research/$1"
  mkdir -p "$d"
  printf '%s' "$d"
}

# RULE 13: one Monid call at a time. Concurrent calls come back as HTML error pages
# that read exactly like running out of credit. mkdir is the portable atomic lock --
# flock does not exist on macOS.
#
# Two research scripts may run at once (the promoter search and the niche search do).
# The lock still lets one call through at a time, and it gives the scripts turns: a script
# that waits writes its pid into research/.monid.queue/, and the script that made the last
# call does not take the lock again while another live script waits. So the two scripts
# alternate, call by call, and neither waits for the other to finish.
# The lock holds its owner's pid: a lock whose owner is dead (a killed run) is removed.
QUEUE="$PROJ_ROOT/research/.monid.queue"
LAST="$PROJ_ROOT/research/.monid.last"

_alive() { [ -n "$1" ] && kill -0 "$1" 2>/dev/null; }

# 0 when another live script waits for a turn. Removes the entries of dead scripts.
_others_wait() {
  local f pid found=1
  for f in "$QUEUE"/*; do
    [ -e "$f" ] || continue
    pid=$(basename "$f")
    [ "$pid" = "$$" ] && continue
    if _alive "$pid"; then found=0; else rm -f "$f"; fi
  done
  return $found
}

monid_lock() {
  local waited=0 owner
  mkdir -p "$(dirname "$LOCK")" "$QUEUE"
  : > "$QUEUE/$$"
  while :; do
    # Fair turns: the last caller lets a waiting script go first.
    if [ "$(cat "$LAST" 2>/dev/null)" = "$$" ] && _others_wait; then
      :
    elif mkdir "$LOCK" 2>/dev/null; then
      echo "$$" > "$LOCK/pid"
      break
    else
      owner=$(cat "$LOCK/pid" 2>/dev/null || true)
      if [ -n "$owner" ] && ! _alive "$owner"; then
        echo "  the Monid lock's owner ($owner) is gone -- removing the lock" >&2
        rm -rf "$LOCK"; continue
      fi
    fi
    if [ "$waited" -eq 0 ]; then echo "  waiting for a turn at the Monid lock ($LOCK)"; fi
    sleep 1
    waited=$((waited + 1))
    if [ "$waited" -ge 900 ]; then
      rm -f "$QUEUE/$$"
      echo "  lock held for 15 minutes -- if nothing else is running: rm -rf $LOCK" >&2
      return 1
    fi
  done
  rm -f "$QUEUE/$$"
  echo "$$" > "$LAST"
  trap 'rm -rf "$LOCK" 2>/dev/null || true; rm -f "$QUEUE/$$"' EXIT INT TERM
}

monid_unlock() {
  [ "$(cat "$LOCK/pid" 2>/dev/null)" = "$$" ] && rm -rf "$LOCK"
  trap - EXIT INT TERM
}

# Returns 0 having left valid JSON at <outfile>. Idempotent: a previous run's output
# that still parses is reused and costs nothing, which is what makes R1-R3 resumable.
# The Monid key is not part of setup: it is asked for just in time, right before the
# first search (the setup skill, § 4, The Monid key; the apps skill, § The Monid step).
# A script run before that stops here, before any call. apps.sh calls it before a round.
monid_ready() {
  command -v monid >/dev/null 2>&1 || {
    echo "monid not found -- the Monid step comes first (the setup skill, § 4, The Monid key):" >&2
    echo "  npm install -g @monid-ai/cli, then ./ugckit key, then scripts/doctor.py --monid" >&2; return 1; }
  if [ -z "${MONID_API_KEY:-}" ] && ! grep -qE '^[[:space:]]*MONID_API_KEY=[^[:space:]]' "$PROJ_ROOT/.env" 2>/dev/null; then
    echo "no Monid key yet -- the research spends through it. The Monid step comes first" >&2
    echo "  (the setup skill, § 4, The Monid key): the user runs ./ugckit key, then scripts/doctor.py --monid" >&2
    return 1
  fi
}

# A run is started without a wait and then collected by its run id. Measured Dec 2026 (the
# last 100 runs of this kit): the apify tiktok-scraper at 40 results took 4-24 s, the
# Photo tab 4-17 s. A busy moment at the actor can take minutes. The CLI's own wait
# (`monid run -w`) ends with "Polling timed out" and no run id, and a retry then pays for a
# second run. So the run id is kept in <outfile>.run until the run ends: a script that
# stops, or is killed, collects that run on its next start (`monid runs get -r <id>`).
# The start itself can fail with no run id (an HTML 504 after about 120 s, seen 3 times on
# 9 Dec 2026) while Monid has made the run: _monid_find looks for it before a retry starts
# a new one.
# MONID_WAIT is how long one call waits for its run, in seconds (15 minutes by default).
MONID_WAIT="${MONID_WAIT:-900}"
_MONID_ENDED=" COMPLETED FAILED BLOCKED STOPPED TIME_OUT TIMED_OUT "

# Reads one JSON answer of `monid run -j` or `monid runs get -j`. Prints "<status> <run id>
# <message>". For a completed run, writes its result to <tmp>, as `monid run -o` does, and
# adds the run's cost to MONID_COSTS (monid_cost_total).
#   A large result comes as a link ({"data": {"download_link": ...}}, seen 9 Dec 2026 on
#   ScrapeCreators): the file behind the link is the result. A link that does not answer
#   reads as a run still going, so the run is read again, never started again.
#   A run that ended with HTTP 404 (a missing account) is written as {"missing": true}.
#   Any other failed run writes nothing: the call failed.
_monid_read() {
  python3 - "$1" "$2" <<'PY'
import json, os, sys, urllib.request
src, tmp = sys.argv[1], sys.argv[2]
try:
    d = json.loads(open(src, encoding="utf-8").read(), strict=False)
except Exception:
    print("BAD - the CLI's answer is not JSON"); sys.exit(0)
if not isinstance(d, dict):
    print("BAD - the CLI's answer is not a run"); sys.exit(0)
if d.get("error") and not d.get("runId"):
    e = d["error"] if isinstance(d["error"], dict) else {"message": str(d["error"])}
    print("ERROR -", " ".join(str(e.get("message") or e.get("code") or "error").split())[:160]); sys.exit(0)
st, rid = d.get("status") or "UNKNOWN", d.get("runId") or "-"
if st in ("COMPLETED", "FAILED", "BLOCKED", "STOPPED", "TIME_OUT", "TIMED_OUT"):
    pr = d.get("providerResponse") or {}
    res = pr.get("data")
    if res is None: res = d.get("output")
    link = res.get("data", {}).get("download_link") if isinstance(res, dict) and isinstance(res.get("data"), dict) else None
    if st == "COMPLETED" and link:
        try:
            raw = urllib.request.urlopen(urllib.request.Request(link, headers={"User-Agent": "ugckit"}), timeout=120).read()
            res = json.loads(raw.decode("utf-8"), strict=False)
        except Exception as e:
            print("RUNNING", rid, "the result's download link did not answer:", str(e)[:80]); sys.exit(0)
    if st == "COMPLETED" and res:
        json.dump(res, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
    elif pr.get("httpStatus") == 404:
        json.dump({"missing": True}, open(tmp, "w", encoding="utf-8"))
    cost = (d.get("cost") or {}).get("value") if isinstance(d.get("cost"), dict) else None
    if cost and os.environ.get("MONID_COSTS"):
        open(os.environ["MONID_COSTS"], "a").write(f"{rid} {cost}\n")
print(st, rid, "-")
PY
}

# Finds the run a failed start made: the account's recent runs (`monid runs list`) of the
# same provider and endpoint, made since <since> (epoch seconds, less a minute), whose input
# is the same (`monid runs get`). Prints its id, or nothing. Monid can make the run up to
# about 45 s after the CLI gets the 504 (seen 9 Dec 2026), so it looks for 2 minutes: at
# once, then every 15 s. Free: listing and reading runs costs nothing.
#   _monid_find <provider> <endpoint> <input-json> <since>
_monid_find() {
  python3 - "$@" <<'PY'
import json, os, subprocess, sys, time
from datetime import datetime
prov, ep, inp, since = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) - 60
env = dict(os.environ, NO_COLOR="1")
def mj(*a):
    try:
        r = subprocess.run(["monid", *a, "-j"], capture_output=True, text=True, env=env, timeout=150)
        return json.loads(r.stdout, strict=False)
    except Exception:
        return {}
try:
    want = json.loads(inp, strict=False)
except Exception:
    sys.exit(0)
checked = set()
for look in range(9):
    if look:
        time.sleep(15)
    for r in mj("runs", "list", "-l", "50").get("items") or []:
        if r.get("runId") in checked:
            continue
        if r.get("provider") != prov or r.get("endpoint") != ep:
            continue
        try:
            made = datetime.fromisoformat(r["createdAt"].replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        if made < since:
            continue
        checked.add(r.get("runId"))
        got = mj("runs", "get", "-r", r["runId"]).get("input") or {}
        if want in (got.get("body"), got.get("queryParams")):
            print(r["runId"]); sys.exit(0)
PY
}

# Starts one run. Prints its run id when it is still going (and keeps it in <out>.run);
# prints nothing when it ended at once (its result is in <tmp>) or did not start (<err>).
# <how> is "query" for an endpoint that takes query parameters, not a body.
_monid_start() {
  local provider="$1" endpoint="$2" input="$3" out="$4" tmp="$5" err="$6" how="${7:-body}" st rid why since flag=-i
  [ "$how" = query ] && flag=--query
  since=$(date +%s)
  NO_COLOR=1 monid run -p "$provider" -e "$endpoint" "$flag" "$input" -j >"$out.resp" 2>"$err" || true
  read -r st rid why <<< "$(_monid_read "$out.resp" "$tmp")"
  rm -f "$out.resp"
  # A start can fail at the gateway (an HTML 504 page after about 120 s, measured Dec 2026)
  # after Monid has made the run. That run is paid for. Look for it before anything new.
  case "$st" in
    ERROR|BAD)
      rid=$(_monid_find "$provider" "$endpoint" "$input" "$since")
      if [ -n "$rid" ]; then
        echo "$rid" > "$out.run"
        echo "  the start failed ($why), but Monid made the run $rid: collecting it. No new run, no new cost." >&2
        printf '%s' "$rid"; return 0
      fi ;;
  esac
  case "$st" in
    ERROR|BAD) echo "$why" >> "$err" ;;
    *) case "$_MONID_ENDED" in
         *" $st "*) [ -s "$tmp" ] || echo "the run ended $st with no result" >> "$err" ;;
         *) echo "$rid" > "$out.run"; echo "  run $rid started" >&2; printf '%s' "$rid" ;;
       esac ;;
  esac
}

# Waits for a run that is going, up to MONID_WAIT seconds, a minute at a time. 0: it ended
# (its result, if any, is in <tmp>). 2: it is still going; <out>.run keeps its id.
_monid_collect() {
  local rid="$1" out="$2" tmp="$3" err="$4" start=$SECONDS st _r why
  while :; do
    NO_COLOR=1 monid runs get -r "$rid" -w 60 -j >"$out.resp" 2>>"$err" || true
    read -r st _r why <<< "$(_monid_read "$out.resp" "$tmp")"
    rm -f "$out.resp"
    case "$_MONID_ENDED" in
      *" $st "*)
        rm -f "$out.run"
        [ -s "$tmp" ] || echo "the run $rid ended $st with no result" >> "$err"
        return 0 ;;
    esac
    [ $((SECONDS - start)) -ge "$MONID_WAIT" ] && return 2
    case "$why" in
      *"timed out"*|-) echo "  the run $rid is still going at Monid ($((SECONDS - start)) s so far). It is paid for once and will be collected; waiting." >&2 ;;
      *) echo "  could not read the run $rid ($why); trying again in 10 s. The run is not started again." >&2; sleep 10 ;;
    esac
  done
}

# Returns 0 with the result at <outfile>; 1 when the call failed after MONID_TRIES attempts
# (3; a fallback chain then moves on); 2 when its run is still going at Monid after
# MONID_WAIT (it is paid for: a chain stops and a re-run collects it); 3 for the key or an
# empty wallet (nothing else can answer either). <how>: "query" for query parameters.
MONID_TRIES="${MONID_TRIES:-3}"
# The wallet is empty below one cent: "Balance: $0.00" or "$0.004" is empty, "$0.05" is not.
_wallet_empty() {
  local v
  v=$(printf '%s' "$1" | tr -d '$,' | grep -oE '[-]?[0-9]+(\.[0-9]+)?' | head -1)
  [ -n "$v" ] && awk -v v="$v" 'BEGIN { exit !(v < 0.01) }'
}

monid_run() {
  local provider="$1" endpoint="$2" input="$3" out="$4" how="${5:-body}"

  if [ -s "$out" ] && json_rows "$out" >/dev/null; then
    echo "  have $(basename "$out") already ($(json_rows "$out") rows) — skipping"
    return 0
  fi

  monid_ready || return 1
  monid_lock || return 1
  echo "  monid run -p $provider -e $endpoint"
  local tmp="$out.part" err="$out.err" attempt=1 wait=20
  # An HTML error page instead of JSON is transient: Monid or the upstream actor was
  # busy. It also happens with nothing else running, so the lock alone is not enough.
  # Retry, waiting longer each time. The wallet is checked once so an empty one is not
  # mistaken for a bad moment (rule 13).
  while :; do
    rm -f "$tmp"
    # Started, then collected by its run id (_monid_start, _monid_collect). The answer
    # goes to a file, not the terminal: a 50-post scrape is thousands of lines of noise in
    # the agent's context.
    local rid="" rc=0
    if [ -s "$out.run" ]; then
      rid=$(cat "$out.run")
      echo "  collecting run $rid: it started earlier and was not finished. No new run, no new cost."
    else
      rid=$(_monid_start "$provider" "$endpoint" "$input" "$out" "$tmp" "$err" "$how")
    fi
    if [ -n "$rid" ]; then
      _monid_collect "$rid" "$out" "$tmp" "$err" || rc=$?
      if [ "$rc" = 2 ]; then
        monid_unlock; rm -f "$tmp"
        echo "  the run $rid is still going at Monid after $((MONID_WAIT / 60)) minutes. Monid did not fail." >&2
        echo "  It is paid for once. Re-run this exact command: it collects that run and does not start" >&2
        echo "  a new one. Everything already downloaded is kept." >&2
        return 2
      fi
    fi
    if [ -s "$tmp" ] && json_rows "$tmp" >/dev/null; then
      rm -f "$err"
      break
    fi
    # Why did it fail? Show the last real line of the CLI's message, or the start of
    # the file if the CLI thought it succeeded (RULE 14: a non-empty file is not data).
    local why
    why=$(grep -v '^\s*$' "$err" 2>/dev/null | tail -1 | cut -c1-160)
    [ -n "$why" ] || why=$(head -c 160 "$tmp" 2>/dev/null | tr '\n' ' ')
    echo "  attempt $attempt failed: $why" >&2
    if grep -qi 'unauthori\|401\|invalid.*key\|no api key' "$err" 2>/dev/null; then
      echo "  that is the key, not the API. Fix it with: ./ugckit key" >&2
      monid_unlock; rm -f "$tmp"; return 3
    fi
    if [ "$attempt" -eq 1 ]; then
      local bal
      bal=$(NO_COLOR=1 monid balance 2>/dev/null | grep -o 'Balance: .*' || true)
      [ -n "$bal" ] && echo "  wallet: $bal" >&2
      if _wallet_empty "$bal"; then
        echo "  the wallet is empty -- top up at https://app.monid.ai, then re-run" >&2
        monid_unlock; rm -f "$tmp"; return 3
      fi
    fi
    if [ "$attempt" -ge "$MONID_TRIES" ]; then
      monid_unlock; rm -f "$tmp"
      echo "  gave up after $MONID_TRIES attempt(s) at $provider $endpoint. Everything already downloaded is kept." >&2
      echo "  (full error: $err)" >&2
      return 1
    fi
    echo "  waiting ${wait}s, then retrying ($((attempt + 1))/$MONID_TRIES)" >&2
    sleep "$wait"; wait=$((wait * 3)); attempt=$((attempt + 1))
  done
  monid_unlock
  mv "$tmp" "$out"
  return 0
}

# ---------------------------------------------------------------- the fallback chains
# A chain is a list of endpoints for one kind of call. The first answers; when it keeps
# failing (monid_run returns 1: an error page after its retries) or finds nothing, the next
# one answers that call, and the run says so in one line. A run that is still going (2) or
# a key or wallet problem (3) stops the chain: the run is paid for and is collected on the
# next start, never paid twice. The raw answers stay in <dir>/.raw/ (a resumed call reads
# them again for free, and collects a run that was left going, before any other endpoint);
# the file the readers see is normalised by search_norm.py.
NORM="$PROJ_ROOT/scripts/search_norm.py"

# The real cost of the runs read since monid_cost_reset, from the cost Monid reports for
# each (deduplicated by run id).
MONID_COSTS="${MONID_COSTS:-$(mktemp "${TMPDIR:-/tmp}/ugckit-monid-costs.XXXXXX")}"
export MONID_COSTS
monid_cost_reset() { : > "$MONID_COSTS"; }
monid_cost_total() {
  python3 - "$MONID_COSTS" <<'PY'
import sys
c = {}
for l in open(sys.argv[1]):
    p = l.split()
    if len(p) == 2:
        c[p[0]] = float(p[1])
print(f"{sum(c.values()):.4f}")
PY
}

# The endpoint of a chain to start with: the one whose run was left going, else the first.
#   _chain_start <raw-prefix> <tag> [tag ...]
_chain_start() {
  local pre="$1" t f; shift
  for t in "$@"; do
    for f in "$pre".$t.*.run "$pre".$t.run; do
      [ -s "$f" ] && { printf '%s' "$t"; return 0; }
    done
  done
  printf '%s' "$1"
}

# The days of a post window, and ScrapeCreators' name for it.
_window_days() { case "$1" in THIS_MONTH) echo 30 ;; LAST_THREE_MONTHS) echo 90 ;; *) echo 180 ;; esac; }
_window_sc() { case "$1" in THIS_MONTH) echo this-month ;; LAST_THREE_MONTHS) echo last-3-months ;; *) echo last-6-months ;; esac; }

# The posts one leg of the post search has on disk (unique, at most MAXITEMS).
_post_count() { local src="$1" pre="$2"; shift 2; python3 "$NORM" posts "$src" "${MAXITEMS:-40}" "$pre.count.tmp" "$@"; rm -f "$pre.count.tmp"; }

_post_leg_tikhub() {  # <kw> <window> <raw-prefix>
  local kw="$1" days pre="$3" p=0 off=0 n more nxt pages=()
  days=$(_window_days "$2")
  while [ "$p" -lt $(( ${MAXITEMS:-40} / 20 + 2 )) ]; do
    monid_run tikhub /api/v1/tiktok/app/v3/fetch_video_search_result \
      "{\"keyword\":\"$kw\",\"sort_type\":1,\"publish_time\":$days,\"count\":20,\"offset\":$off}" "$pre.tikhub.p$p.json" >/dev/null || return $?
    pages+=("$pre.tikhub.p$p.json")
    read -r n more nxt <<< "$(python3 "$NORM" page post tikhub "$pre.tikhub.p$p.json")"
    p=$((p + 1))
    [ "$more" = 1 ] && [ "$n" -gt 0 ] || break
    [ "$(_post_count tikhub "$pre" "${pages[@]}")" -ge "${MAXITEMS:-40}" ] && break
    case "$nxt" in ''|-|*[!0-9]*) off=$((off + 20)) ;; *) off=$nxt ;; esac
  done
}

_post_leg_scrapecreators() {
  local kw="$1" win pre="$3" p=0 cur="" n more nxt pages=()
  win=$(_window_sc "$2")
  while [ "$p" -lt $(( ${MAXITEMS:-40} / 30 + 2 )) ]; do
    monid_run scrapecreators /tiktok/search-keyword \
      "{\"query\":\"$kw\",\"date_posted\":\"$win\",\"sort_by\":\"most-liked\"${cur:+,\"cursor\":\"$cur\"}}" "$pre.scrapecreators.p$p.json" query >/dev/null || return $?
    pages+=("$pre.scrapecreators.p$p.json")
    read -r n more nxt <<< "$(python3 "$NORM" page post scrapecreators "$pre.scrapecreators.p$p.json")"
    p=$((p + 1))
    [ "$more" = 1 ] && [ "$n" -gt 0 ] && [ "$nxt" != - ] || break
    [ "$(_post_count scrapecreators "$pre" "${pages[@]}")" -ge "${MAXITEMS:-40}" ] && break
    cur=$nxt
  done
}

_post_leg_apidojo() {
  monid_run apify /apidojo/tiktok-scraper \
    "{\"keywords\":[\"$1\"],\"sortType\":\"MOST_LIKED\",\"dateRange\":\"$2\",\"maxItems\":${MAXITEMS:-40}}" "$3.apidojo.p0.json" >/dev/null
}

# The post search: one keyword, one window, MAXITEMS posts (40), most liked first. Writes
# <outfile> as a list of apidojo-shaped rows (search_norm.py posts). 0 with the file
# written; 1 when every endpoint failed; 2 or 3 as monid_run.
#   post_search <keyword> <window> <outfile>
POST_CHAIN="tikhub scrapecreators apidojo"
post_search() {
  local kw="$1" win="$2" out="$3" raw pre start t go=0 rc n prev="" empty=""
  if [ -s "$out" ] && json_rows "$out" >/dev/null; then
    echo "  have $(basename "$out") already ($(json_rows "$out") rows) — skipping"; return 0
  fi
  raw="$(dirname "$out")/.raw"; mkdir -p "$raw"
  pre="$raw/$(basename "$out" .json)"
  start=$(_chain_start "$pre" $POST_CHAIN)
  for t in $POST_CHAIN; do
    [ "$t" = "$start" ] && go=1
    [ "$go" = 1 ] || continue
    [ -n "$prev" ] && echo "  $prev; moving on to $t for this search"
    rc=0; "_post_leg_$t" "$kw" "$win" "$pre" || rc=$?
    case "$rc" in
      0) n=$(python3 "$NORM" posts "$t" "${MAXITEMS:-40}" "$out.try" "$pre.$t".p*.json)
         if [ "$n" -gt 0 ]; then mv "$out.try" "$out"; echo "  $n posts ($t)"; return 0; fi
         [ -n "$empty" ] || { mv "$out.try" "$out.empty"; empty=1; }
         rm -f "$out.try"; prev="$t found no posts" ;;
      2|3) return "$rc" ;;
      *) prev="$t keeps failing" ;;
    esac
  done
  if [ -n "$empty" ]; then mv "$out.empty" "$out"; echo "  0 posts (every endpoint)"; return 0; fi
  echo "  $prev; no endpoint is left for this search. Re-run later: what was paid for is kept." >&2
  return 1
}

# The slideshow search, paged deep: photo.<slug>.p<N>.json in <dir>, page 0 up to
# PHOTO_PAGES-1, in the Photo tab's shape. The Photo tab (TikHub fetch_search_photo) first:
# page 0 has no search_id; every later page passes page 0's extra.logid and the previous
# page's cursor as offset. When the tab keeps failing, or its page 0 is empty, the search
# goes on with anyapi /tiktok.search_photos from the page it reached (its pages normalised
# to the tab's shape, its raw answers in <dir>/.raw/). It stops when has_more is 0, a page
# is empty, or a page brings no new post. A page already on disk is read again for free, so
# a stopped run resumes where it ended. <from> (optional) is a folder whose pages of the
# same search are copied first, free (R2 copies R1's). Adds each page it paid for to
# PHOTO_CALLS.
#   photo_search <keyword> <dir> <slug> [from]
photo_search() {
  local kw="$1" dir="$2" slug="$3" from="${4:-}" p=0 out before items more cur sid="" fresh rc src=tikhub acur=""
  local seen="$dir/.photo.$slug.ids" raw="$dir/.raw"
  mkdir -p "$raw"
  : > "$seen"
  cur=0
  # A search that moved on to anyapi before stays there.
  if grep -qs '"source": "anyapi"' "$dir"/photo."$slug".p*.json || ls "$raw"/photo."$slug".anyapi.p*.json.run >/dev/null 2>&1; then src=anyapi; fi
  while [ "$p" -lt "$PHOTO_PAGES" ]; do
    out="$dir/photo.$slug.p$p.json"
    if [ -n "$from" ] && [ ! -s "$out" ] && [ -s "$from/photo.$slug.p$p.json" ] && json_rows "$from/photo.$slug.p$p.json" >/dev/null; then
      cp "$from/photo.$slug.p$p.json" "$out"; echo "  page $p: R1 already has it, copied, free"
    fi
    before=$([ -s "$out" ] && echo 1 || echo 0)
    if [ "$src" = tikhub ]; then
      rc=0
      monid_run tikhub /api/v1/tiktok/web/fetch_search_photo \
        "{\"keyword\":\"$kw\",\"count\":\"20\",\"offset\":\"$cur\"${sid:+,\"search_id\":\"$sid\"}}" "$out" >/dev/null || rc=$?
      case "$rc" in 2|3) break ;; esac
      if [ "$rc" = 1 ] || { [ "$p" = 0 ] && [ "$(python3 "$NORM" page photo tikhub "$out" | cut -d' ' -f1)" = 0 ]; }; then
        echo "  the Photo tab $([ "$rc" = 1 ] && echo "keeps failing" || echo "found no slideshows"); moving on to anyapi /tiktok.search_photos for this search"
        [ "$rc" = 1 ] || mv "$out" "$raw/photo.$slug.tikhub-empty.p$p.json"
        src=anyapi; before=0; acur=""
      fi
    fi
    if [ "$src" = anyapi ]; then
      if [ ! -s "$out" ]; then
        rc=0
        monid_run anyapi /tiktok.search_photos \
          "{\"query\":\"$kw\",\"limit\":30,\"max_cost_usd\":0.0018${acur:+,\"cursor\":\"$acur\"}}" "$raw/photo.$slug.anyapi.p$p.json" >/dev/null || rc=$?
        [ "$rc" = 0 ] || { echo "  anyapi /tiktok.search_photos keeps failing too; the search stops at page $p"; break; }
        python3 "$NORM" page photo anyapi "$raw/photo.$slug.anyapi.p$p.json" "$out" >/dev/null
      fi
    fi
    [ "$before" = 0 ] && PHOTO_CALLS=$((PHOTO_CALLS + 1))
    facts=$(python3 - "$out" "$seen" "$cur" <<'PY'
import json, sys
d = json.loads(open(sys.argv[1], encoding="utf-8").read(), strict=False)
if isinstance(d, dict) and "item_list" not in d and isinstance(d.get("data"), dict):
    d = d["data"]
items = (d.get("item_list") if isinstance(d, dict) else None) or []
seen = set(open(sys.argv[2]).read().split())
new = [str(i.get("id")) for i in items if isinstance(i, dict) and i.get("id") and str(i.get("id")) not in seen]
open(sys.argv[2], "a").write("".join(i + "\n" for i in new))
cur = d.get("cursor") if isinstance(d, dict) else None
sid = ((d.get("extra") or {}).get("logid") or (d.get("log_pb") or {}).get("impr_id") or "-") if isinstance(d, dict) else "-"
more = 1 if isinstance(d, dict) and d.get("has_more") in (1, True, "1") else 0
nxt = int(cur) if str(cur or "").isdigit() else int(sys.argv[3]) + 20
print(len(items), len(new), more, nxt, sid, str(cur or "-").replace(" ", ""))
PY
) || break
    read -r items fresh more cur facts acur <<< "$facts"
    [ "$acur" = "-" ] && acur=""
    [ -n "$sid" ] || { [ "$facts" = "-" ] || sid=$facts; }
    p=$((p + 1))
    if [ "$more" != 1 ] || [ "$items" = 0 ] || [ "$fresh" = 0 ]; then break; fi
    [ "$src" = anyapi ] || [ -n "$sid" ] || { echo "  no search_id on page 0; stopping" >&2; break; }
  done
  echo "  $p pages, $(grep -c . "$seen" || true) slideshows"
  rm -f "$seen"
}

# One page of the niche search's general door, in TikHub's shape: TikHub
# fetch_general_search_result (most liked, publish_time on the server), then the Top tab
# (scrapecreators /tiktok/search-top, $0.00188 a page of 30, the same filters), normalised.
#   general_page <keyword> <publish-time-days> <offset> <outfile>
_top_time() { case "$1" in 1) echo yesterday ;; 7) echo this-week ;; 30) echo this-month ;; 90) echo last-3-months ;; 180) echo last-6-months ;; *) echo all-time ;; esac; }
general_page() {
  local kw="$1" days="$2" off="$3" out="$4" raw rc=0 n
  if [ -s "$out" ] && json_rows "$out" >/dev/null; then return 0; fi
  raw="$(dirname "$out")/.raw"; mkdir -p "$raw"
  local alt="$raw/$(basename "$out" .json).scrapecreators.json"
  if [ ! -s "$alt.run" ]; then
    monid_run tikhub /api/v1/tiktok/app/v3/fetch_general_search_result \
      "{\"keyword\":\"$kw\",\"sort_type\":1,\"publish_time\":$days,\"count\":20,\"offset\":$off}" "$out" >/dev/null || rc=$?
    case "$rc" in 2|3) return "$rc" ;; esac
    if [ "$rc" = 0 ]; then
      n=$(python3 "$NORM" page general tikhub "$out" | cut -d' ' -f1)
      [ "$n" -gt 0 ] || [ "$off" != 0 ] && return 0
      mv "$out" "$raw/$(basename "$out" .json).tikhub-empty.json"
      echo "  the general search found no posts; moving on to scrapecreators /tiktok/search-top for this page"
    else
      echo "  the general search keeps failing; moving on to scrapecreators /tiktok/search-top for this page"
    fi
  fi
  rc=0
  monid_run scrapecreators /tiktok/search-top \
    "{\"query\":\"$kw\",\"publish_time\":\"$(_top_time "$days")\",\"sort_by\":\"most-liked\"$([ "$off" != 0 ] && printf ',\"cursor\":%s' "$off")}" "$alt" query >/dev/null || rc=$?
  [ "$rc" = 0 ] || return "$rc"
  python3 "$NORM" page general scrapecreators "$alt" "$out" >/dev/null
}

# The account search: up to 20 accounts as TikTok search ranks them, written as
# {"results": [{username, display_name, follower_count, video_count, bio}]}. everyinfra
# /tiktok/user_search, then anyapi /tiktok.search_users, then scrapecreators
# /tiktok/search-users. The last two also give the bio.
#   account_search <query> <outfile>
account_search() {
  local q="$1" out="$2" raw pre t rc n prev="" go=0 start
  if [ -s "$out" ] && json_rows "$out" >/dev/null; then return 0; fi
  raw="$(dirname "$out")/.raw"; mkdir -p "$raw"
  pre="$raw/$(basename "$out" .json)"
  start=$(_chain_start "$pre" everyinfra anyapi scrapecreators)
  for t in everyinfra anyapi scrapecreators; do
    [ "$t" = "$start" ] && go=1
    [ "$go" = 1 ] || continue
    [ -n "$prev" ] && echo "  $prev; moving on to $t for this account search"
    rc=0
    case "$t" in
      everyinfra) monid_run everyinfra /tiktok/user_search "{\"keyword\":\"$q\"}" "$pre.$t.json" >/dev/null || rc=$? ;;
      anyapi) monid_run anyapi /tiktok.search_users "{\"query\":\"$q\",\"max_cost_usd\":0.0006}" "$pre.$t.json" >/dev/null || rc=$? ;;
      scrapecreators) monid_run scrapecreators /tiktok/search-users "{\"query\":\"$q\"}" "$pre.$t.json" query >/dev/null || rc=$? ;;
    esac
    case "$rc" in
      0) n=$(python3 "$NORM" accounts "$t" "$pre.$t.json" "$out.try")
         if [ "$n" -gt 0 ] || [ "$t" = scrapecreators ]; then mv "$out.try" "$out"; return 0; fi
         rm -f "$out.try"; prev="$t found no accounts" ;;
      2|3) return "$rc" ;;
      *) prev="$t keeps failing" ;;
    esac
  done
  echo "  $prev; no endpoint is left for this account search" >&2
  return 1
}

# One profile, for its bio: {"user": {uniqueId, nickname, signature, followerCount}}, or
# {"missing": true} for an account that does not exist (HTTP 404). litescrape
# /tiktok/profile, then crawl4ai /tiktok/profile, then anyapi /tiktok.profile; one attempt
# each, as the bios are many and cheap.
#   profile_lookup <handle> <outfile>
profile_lookup() {
  local h="$1" out="$2" raw pre t rc prev="" go=0 start
  if [ -s "$out" ] && json_rows "$out" >/dev/null; then return 0; fi
  raw="$(dirname "$out")/.raw"; mkdir -p "$raw"
  pre="$raw/$(basename "$out" .json)"
  start=$(_chain_start "$pre" litescrape crawl4ai anyapi)
  for t in litescrape crawl4ai anyapi; do
    [ "$t" = "$start" ] && go=1
    [ "$go" = 1 ] || continue
    [ -n "$prev" ] && echo "  @$h: $prev; moving on to $t"
    rc=0
    case "$t" in
      litescrape) MONID_TRIES=1 monid_run litescrape /tiktok/profile "{\"handle\":\"$h\"}" "$pre.$t.json" query >/dev/null 2>&1 || rc=$? ;;
      crawl4ai) MONID_TRIES=1 monid_run crawl4ai /tiktok/profile "{\"username\":\"$h\"}" "$pre.$t.json" >/dev/null 2>&1 || rc=$? ;;
      anyapi) MONID_TRIES=1 monid_run anyapi /tiktok.profile "{\"handle\":\"$h\",\"max_cost_usd\":0.0003}" "$pre.$t.json" >/dev/null 2>&1 || rc=$? ;;
    esac
    case "$rc" in
      0) python3 "$NORM" profile "$t" "$pre.$t.json" "$out" >/dev/null && return 0
         prev="$t gave no profile" ;;
      2|3) return "$rc" ;;
      *) prev="$t failed" ;;
    esac
  done
  return 1
}

# One chain call, the common part: <out> is written from the leg that answered.
#   _chain <what> <outfile> <norm-kind> <legs> -- then _leg_<kind>_<tag> <raw> is called per leg
# Each _leg_ function runs one monid_run into <raw>; the normaliser (search_norm.py
# <norm-kind> <tag> <raw> <out>) prints the rows it wrote. 0 rows moves on, except at the
# last leg, whose empty answer is kept. Prints "<what>: <tag> keeps failing; moving on to
# <next>" once per move.
_chain() {
  local what="$1" out="$2" kind="$3" legs="$4" raw pre start t go=0 rc n prev="" empty=""
  if [ -s "$out" ] && json_rows "$out" >/dev/null; then return 0; fi
  raw="$(dirname "$out")/.raw"; mkdir -p "$raw"
  pre="$raw/$(basename "$out" .json)"
  start=$(_chain_start "$pre" $legs)
  for t in $legs; do
    [ "$t" = "$start" ] && go=1
    [ "$go" = 1 ] || continue
    [ -n "$prev" ] && echo "  $what: $prev; moving on to $t" >&2
    rc=0; "_leg_${kind}_$t" "$pre.$t.json" >/dev/null || rc=$?
    case "$rc" in
      0) n=$(python3 "$NORM" "$kind" "$t" "$pre.$t.json" "$out.try" 2>/dev/null || echo 0)
         if [ "${n:-0}" -gt 0 ]; then mv "$out.try" "$out"; return 0; fi
         [ -n "$empty" ] || { [ -s "$out.try" ] && mv "$out.try" "$out.empty" && empty=1; }
         rm -f "$out.try"; prev="$t found nothing" ;;
      2|3) return "$rc" ;;
      *) prev="$t keeps failing" ;;
    esac
  done
  if [ -n "$empty" ]; then mv "$out.empty" "$out"; return 0; fi
  echo "  $what: $prev; no endpoint is left. Re-run later: what was paid for is kept." >&2
  return 1
}

# A creator's posts (the harvest, niche-fetch): <n> posts, popular (the most liked first)
# or latest; NOPIN=1 leaves pinned posts out. <outfile> is a list of apidojo-shaped rows,
# with the video and slide links of the media. apify /apidojo/tiktok-profile-scraper
# ($0.00045 a result), then tikhub fetch_user_post_videos ($0.001 a call) and
# scrapecreators /tiktok/profile-videos ($0.00188 a call).
#   user_posts <handle> <popular|latest> <n> <outfile>
# TikHub's sort_type 1 ("hot") is not honoured (tested 9 Dec 2026: the page came back
# newest first), so for the popular posts ScrapeCreators (sort_by popular) comes before it,
# and TikHub's last resort is its latest 35 posts, sorted by likes in search_norm.py.
user_posts() {
  local legs="apidojo tikhub scrapecreators"
  [ "$2" = popular ] && legs="apidojo scrapecreators tikhub"
  UP_H="$1" UP_SORT="$2" UP_N="$3" _chain "@$1 $2 posts" "$4" posts_of "$legs"
}
_leg_posts_of_apidojo() {
  # UP_VIA=url: the post scraper with the profile link (niche-fetch's profile read).
  if [ "${UP_VIA:-}" = url ]; then
    monid_run apify /apidojo/tiktok-scraper "{\"startUrls\":[\"https://www.tiktok.com/@$UP_H\"],\"maxItems\":$UP_N}" "$1"; return
  fi
  monid_run apify /apidojo/tiktok-profile-scraper \
    "{\"usernames\":[\"$UP_H\"],\"profileSorting\":\"$UP_SORT\"$([ "${NOPIN:-0}" = 1 ] && printf ',"excludePinnedPosts":true'),\"maxPostsPerProfile\":$UP_N,\"maxItems\":$UP_N}" "$1"
}
_leg_posts_of_tikhub() {
  monid_run tikhub /api/v1/tiktok/app/v3/fetch_user_post_videos \
    "{\"unique_id\":\"$UP_H\",\"sort_type\":0,\"count\":$([ "$UP_SORT" = popular ] && echo 35 || echo $((UP_N + 5))),\"max_cursor\":0}" "$1" query
}
_leg_posts_of_scrapecreators() {
  monid_run scrapecreators /tiktok/profile-videos \
    "{\"handle\":\"$UP_H\",\"sort_by\":\"$UP_SORT\"$([ "${NOPIN:-0}" = 1 ] && printf ',"include_pinned":false')}" "$1" query
}

# One post by its link (niche-fetch's links that apidojo did not return, and fresh media
# links when a CDN link has expired): a list of one apidojo-shaped row. litescrape
# /tiktok/video ($0.00015), then scrapecreators /tiktok/video ($0.00188).
#   post_detail <post-url> <outfile>
post_detail() { PD_URL="$1" _chain "post ${1##*/}" "$2" post_one "litescrape scrapecreators"; }
_leg_post_one_litescrape() { MONID_TRIES=2 monid_run litescrape /tiktok/video "{\"url\":\"$PD_URL\"}" "$1" query; }
_leg_post_one_scrapecreators() { monid_run scrapecreators /tiktok/video "{\"url\":\"$PD_URL\"}" "$1" query; }

# The comments of one post: {"comments": [...], "total", "source"}, TikTok's comment shape
# (text, digg_count, user.unique_id, reply_comment, is_author_digged), whatever endpoint
# answered. tikhub fetch_video_comments (20, $0.0015), then scrapecreators
# /tiktok/video-comments ($0.00188), then anyapi /tiktok.video_comments (at most $0.0006).
# COMMENTS_FIRST=scraptik puts apify /scraptik/tiktok-comments-scraper-api first (R2's
# comment read: MAXC comments with the replies, $0.00375).
#   comments_read <post-url> <outfile>
comments_read() {
  local legs="tikhub scrapecreators anyapi" id
  [ "${COMMENTS_FIRST:-}" = scraptik ] && legs="scraptik $legs"
  id=$(printf '%s' "$1" | sed -E 's#.*/(video|photo)/([0-9]+).*#\2#')
  CR_URL="$1" CR_ID="$id" _chain "comments of $id" "$2" comments_of "$legs"
}
_leg_comments_of_scraptik() {
  monid_run apify /scraptik/tiktok-comments-scraper-api "{\"listComments_awemeId\":\"$CR_ID\",\"listComments_count\":${MAXC:-40}}" "$1"
}
_leg_comments_of_tikhub() {
  monid_run tikhub /api/v1/tiktok/app/v3/fetch_video_comments "{\"aweme_id\":\"$CR_ID\",\"count\":\"20\",\"cursor\":\"0\"}" "$1"
}
_leg_comments_of_scrapecreators() { monid_run scrapecreators /tiktok/video-comments "{\"url\":\"$CR_URL\"}" "$1" query; }
_leg_comments_of_anyapi() { monid_run anyapi /tiktok.video_comments "{\"url\":\"$CR_URL\",\"max_cost_usd\":0.0006}" "$1"; }

# One hashtag's size (the hashtag pool): TikHub's shape, {"challenge_list": [{"challenge_info":
# {cha_name, view_count, user_count}}]}. tikhub fetch_hashtag_search_result ($0.0015 in the
# kit's figures), then mrscraper /tiktok/hashtag ($0.001), when TikHub fails or has no
# exact match for the tag.
#   hashtag_info <tag> <outfile>
hashtag_info() { HT_TAG="$1" _chain "#$1" "$2" hashtag "tikhub mrscraper"; }
_leg_hashtag_tikhub() {
  monid_run tikhub /api/v1/tiktok/app/v3/fetch_hashtag_search_result "{\"keyword\":\"$HT_TAG\",\"count\":\"20\",\"offset\":\"0\"}" "$1"
}
_leg_hashtag_mrscraper() { monid_run mrscraper /tiktok/hashtag "{\"tag\":\"$HT_TAG\"}" "$1"; }

# The pages one slideshow search may still pay for: 0 when its pages on disk already end
# (has_more 0, or PHOTO_PAGES pages), else the pages left to PHOTO_PAGES. The worst case,
# for the cap check: the search usually ends sooner.
#   photo_pages_left <dir> <slug>
photo_pages_left() {
  python3 - "$1" "$2" "$PHOTO_PAGES" <<'PY'
import json, os, sys
d, slug, cap = sys.argv[1], sys.argv[2], int(sys.argv[3])
p = 0
while p < cap and os.path.exists(os.path.join(d, f"photo.{slug}.p{p}.json")):
    p += 1
if p:
    try:
        j = json.loads(open(os.path.join(d, f"photo.{slug}.p{p - 1}.json"), encoding="utf-8").read(), strict=False)
        if isinstance(j, dict) and "item_list" not in j and isinstance(j.get("data"), dict): j = j["data"]
        if not (isinstance(j, dict) and j.get("has_more") in (1, True, "1") and j.get("item_list")):
            p = cap
    except Exception:
        pass
print(max(cap - p, 0))
PY
}

# RULE 11: the CDN link Monid already returned, fetched directly. Never yt-dlp.
#
# Some networks block one TikTok CDN host and not another (seen Sep 2026: tiktokcdn.com
# hangs, tiktokcdn-us.com answers, from the same machine). A blocked host never refuses,
# it just never answers, so a 180s timeout per file turns one account into hours of
# nothing. Connect fails fast, and after three connect failures in a row a host is
# marked dead for the rest of the run and skipped without waiting.
DEAD_HOSTS=""
_host_of() { printf '%s' "$1" | sed -E 's#^[a-z]+://([^/]+).*#\1#'; }
fetch_cdn() {
  local url="$1" out="$2" host rc
  [ -s "$out" ] && return 0
  [ -n "$url" ] && [ "$url" != "null" ] || { echo "  no url" >&2; return 1; }
  host=$(_host_of "$url")
  case " $DEAD_HOSTS " in *" $host "*) return 1 ;; esac
  curl -sfL --connect-timeout 10 --max-time 180 -A "Mozilla/5.0" \
       -H "Referer: https://www.tiktok.com/" -o "$out.part" "$url"
  rc=$?
  if [ "$rc" -ne 0 ] || [ ! -s "$out.part" ]; then
    rm -f "$out.part"
    # 28 = timed out, 7 = could not connect, 6 = could not resolve: the network, not
    # the URL. Three in a row from one host and it is dead for this run.
    if [ "$rc" = 28 ] || [ "$rc" = 7 ] || [ "$rc" = 6 ]; then
      _CDN_FAILS="${_CDN_FAILS:-} $host"
      if [ "$(printf '%s\n' $_CDN_FAILS | grep -cx "$host")" -ge 3 ]; then
        DEAD_HOSTS="$DEAD_HOSTS $host"
        echo "  $host does not answer from this network -- skipping it for the rest of this run." >&2
        echo "  (a VPN or another network fixes it; the paid data is saved, re-run to fetch later)" >&2
      fi
    fi
    return 1
  fi
  _CDN_FAILS=$(printf '%s\n' ${_CDN_FAILS:-} | grep -vx "$host" | tr '\n' ' ')
  mv "$out.part" "$out"
}

# A cover frame taken from the video itself, for when the cover CDN is blocked but the
# video CDN is not. Reads only the first frame, so it moves a few hundred KB, not the clip.
frame_from_video() {
  local url="$1" out="$2" host
  [ -n "$url" ] && [ "$url" != "null" ] || return 1
  host=$(_host_of "$url")
  case " $DEAD_HOSTS " in *" $host "*) return 1 ;; esac
  ffmpeg -v error -y -rw_timeout 15000000 -user_agent "Mozilla/5.0" \
         -headers $'Referer: https://www.tiktok.com/\r\n' \
         -i "$url" -frames:v 1 -q:v 3 "$out" 2>/dev/null && [ -s "$out" ]
}

# RULE 14: an .mp4 that is really an m4a of the sound is the single most expensive
# failure in this pipeline, because everything downstream keeps going.
verify_video() {
  local f="$1"
  if ffprobe -v error -select_streams v:0 -show_entries stream=codec_type \
       -of csv=p=0 "$f" 2>/dev/null | grep -q video; then
    return 0
  fi
  echo "  no video stream in $(basename "$f") — deleting it (photo post? see RULE 10)" >&2
  rm -f "$f"
  return 1
}

# ffmpeg, not sips: sips is macOS only and ffmpeg is already a hard dependency.
to_jpg() {
  local src="$1" dst="$2" w="${3:-700}"
  ffmpeg -y -loglevel error -i "$src" -vf "scale='min($w,iw)':-2" -q:v 3 "$dst" 2>/dev/null
}

spend() {
  local project="$1" usd="$2"; shift 2
  python3 "$PROJ_ROOT/scripts/state.py" cost "$project" "$usd" "$@"
}
