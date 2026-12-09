#!/usr/bin/env bash
# Shared plumbing for the research stages (R1-R4). Layout: research/<project>/<app>/<handle>/. Sourced, not run.
#
# Every guard in here exists because its absence cost money or left a silent empty
# folder. See AGENTS.md rules 10-14. Do not route around them.
#
#   monid_run <provider> <endpoint> <input-json> <outfile>
#   monid_try <provider> <endpoint> <query-json> <outfile>   one attempt, for a profile's bio
#   fetch_cdn <url> <outfile>
#   verify_video <file>
#   to_jpg <src> <dst> [max-width]
#   spend <project> <usd> <what>
#   research_dir <project>

# The apify TikTok endpoints bill per result, both of them, measured Sep 2026.
PER_RESULT=0.00045
# R1 and R2 (apps.sh, network.sh), measured Dec 2026:
#   the post search runs per keyword over two windows, the last six months and the last
#   month (apidojo dateRange). There is no all-time search.
#   the slideshow search is TikHub fetch_search_photo (the Photo tab, 20 slideshows a page,
#   no date filter: the window is applied when the rows are read, research_rows.py). It is
#   listed at $0.001 a call; the kit counts $0.0015, as the niche search does. It pages on
#   (photo_search, below) to PHOTO_PAGES pages, 25 by default: 500 posts, at most $0.0375 a
#   keyword. It stops early when has_more is 0. Measured Dec 2026, the tab is shallow:
#   "cat care app" ended after 3 pages (44 posts, 17 of the last six months), "cat care"
#   after 6 (113 posts, 37 of the last six months). So a keyword is usually 1-2 cents.
#   Slideshows older than twelve months are dropped (research_rows.PHOTO_MAX_AGE_DAYS).
#   the account search is everyinfra /tiktok/user_search ($0.000556 a call, up to 20
#   accounts). It matches handles and display names, not bios: a bio is read with
#   litescrape /tiktok/profile ($0.00015 a call; a missing account is free).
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
_MONID_ENDED=" COMPLETED FAILED BLOCKED STOPPED TIME_OUT "

# Reads one JSON answer of `monid run -j` or `monid runs get -j`. Prints "<status> <run id>
# <message>". For an ended run, writes its result to <tmp>, as `monid run -o` does.
_monid_read() {
  python3 - "$1" "$2" <<'PY'
import json, sys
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
if st in ("COMPLETED", "FAILED", "BLOCKED", "STOPPED", "TIME_OUT"):
    pr = d.get("providerResponse") or {}
    res = pr.get("data")
    if res is None: res = pr.get("error")
    if res is None: res = d.get("output")
    if res:
        json.dump(res, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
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
_monid_start() {
  local provider="$1" endpoint="$2" input="$3" out="$4" tmp="$5" err="$6" st rid why since
  since=$(date +%s)
  NO_COLOR=1 monid run -p "$provider" -e "$endpoint" -i "$input" -j >"$out.resp" 2>"$err" || true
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

monid_run() {
  local provider="$1" endpoint="$2" input="$3" out="$4"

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
      rid=$(_monid_start "$provider" "$endpoint" "$input" "$out" "$tmp" "$err")
    fi
    if [ -n "$rid" ]; then
      _monid_collect "$rid" "$out" "$tmp" "$err" || rc=$?
      if [ "$rc" = 2 ]; then
        monid_unlock; rm -f "$tmp"
        echo "  the run $rid is still going at Monid after $((MONID_WAIT / 60)) minutes. Monid did not fail." >&2
        echo "  It is paid for once. Re-run this exact command: it collects that run and does not start" >&2
        echo "  a new one. Everything already downloaded is kept." >&2
        return 1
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
      monid_unlock; rm -f "$tmp"; return 1
    fi
    if [ "$attempt" -eq 1 ]; then
      local bal
      bal=$(NO_COLOR=1 monid balance 2>/dev/null | grep -o 'Balance: .*' || true)
      [ -n "$bal" ] && echo "  wallet: $bal" >&2
      case "$bal" in *'$0.0'*) echo "  the wallet is empty -- top up at https://app.monid.ai, then re-run" >&2
                              monid_unlock; rm -f "$tmp"; return 1 ;; esac
    fi
    if [ "$attempt" -ge 3 ]; then
      monid_unlock; rm -f "$tmp"
      echo "  gave up after 3 attempts. Monid is having a bad moment: wait a few minutes and" >&2
      echo "  re-run this exact command. Everything already downloaded is kept." >&2
      echo "  (full error: $err)" >&2
      return 1
    fi
    echo "  waiting ${wait}s, then retrying ($((attempt + 1))/3)" >&2
    sleep "$wait"; wait=$((wait * 3)); attempt=$((attempt + 1))
  done
  monid_unlock
  mv "$tmp" "$out"
  return 0
}

# The slideshow search, paged deep: photo.<slug>.p<N>.json in <dir>, page 0 up to
# PHOTO_PAGES-1. Page 0 has no search_id; every later page passes page 0's extra.logid and
# the previous page's cursor as offset. It stops when has_more is 0, a page is empty, or a
# page brings no new post. A page already on disk is read again for free, so a stopped
# run resumes where it ended. <from> (optional) is a folder whose pages of the same search
# are copied first, free (R2 copies R1's). Adds each page it paid for to PHOTO_CALLS.
#   photo_search <keyword> <dir> <slug> [from]
photo_search() {
  local kw="$1" dir="$2" slug="$3" from="${4:-}" p=0 out before facts items more cur sid="" fresh
  local seen="$dir/.photo.$slug.ids"
  : > "$seen"
  cur=0
  while [ "$p" -lt "$PHOTO_PAGES" ]; do
    out="$dir/photo.$slug.p$p.json"
    if [ -n "$from" ] && [ ! -s "$out" ] && [ -s "$from/photo.$slug.p$p.json" ] && json_rows "$from/photo.$slug.p$p.json" >/dev/null; then
      cp "$from/photo.$slug.p$p.json" "$out"; echo "  page $p: R1 already has it, copied, free"
    fi
    before=$([ -s "$out" ] && echo 1 || echo 0)
    monid_run tikhub /api/v1/tiktok/web/fetch_search_photo \
      "{\"keyword\":\"$kw\",\"count\":\"20\",\"offset\":\"$cur\"${sid:+,\"search_id\":\"$sid\"}}" "$out" >/dev/null || break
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
print(len(items), len(new), more, int(cur) if str(cur or "").isdigit() else int(sys.argv[3]) + 20, sid)
PY
) || break
    read -r items fresh more cur facts <<< "$facts"
    [ -n "$sid" ] || { [ "$facts" = "-" ] || sid=$facts; }
    p=$((p + 1))
    if [ "$more" != 1 ] || [ "$items" = 0 ] || [ "$fresh" = 0 ]; then break; fi
    [ -n "$sid" ] || { echo "  no search_id on page 0; stopping" >&2; break; }
  done
  echo "  $p pages, $(grep -c . "$seen" || true) slideshows"
  rm -f "$seen"
}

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

# One call, one attempt, query parameters (not a body), for the cheap lookups (a profile's
# bio). A 404 is written down as {"missing": true} so the account is not asked for again.
# Returns 0 with valid JSON at <outfile>; 1 on any other failure (nothing written).
monid_try() {
  local provider="$1" endpoint="$2" query="$3" out="$4"
  if [ -s "$out" ] && json_rows "$out" >/dev/null; then return 0; fi
  monid_ready || return 1
  monid_lock || return 1
  local tmp="$out.part" err="$out.err"
  rm -f "$tmp"
  if NO_COLOR=1 monid run -p "$provider" -e "$endpoint" --query "$query" -w 90 -o "$tmp" >/dev/null 2>"$err" \
     && [ -s "$tmp" ] && json_rows "$tmp" >/dev/null; then
    mv "$tmp" "$out"; rm -f "$err"; monid_unlock; return 0
  fi
  rm -f "$tmp"; monid_unlock
  if grep -q 'HTTP 404' "$err" 2>/dev/null; then printf '{"missing": true}\n' > "$out"; rm -f "$err"; return 0; fi
  return 1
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
