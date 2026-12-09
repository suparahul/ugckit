#!/usr/bin/env bash
# The read of a reference video (the reference-read skill): measure it into one folder.
#
#   scripts/reference/read.sh <slug> <source> [start-seconds] [length-seconds]
#
# <source> is a post folder of the research (research/<project>/<app>/<handle>/<post>), a
# post folder of a niche batch (apps/<slug>/niche/batches/<date>/<handle>/<post>), or a
# video file. The reading folder is apps/<slug>/niche/video/readings/<key>/, <key> being
# <platform>-<post_id> (file-<sha256 first 12> for a file). It writes source.json, then
# ingest.sh (the segment, the three cut bands, the contact sheets, the motion energy, the
# manifest, the audio) and transcribe.sh (the two Whisper passes and the pace). Local and
# free. The watching layer (watch.sh, Supagen, about a cent) and the agent's breakdown.md
# and reading.json come after; reading.py check closes the read.
#
# A photo post is refused (AGENTS.md rule 10): it has no video to measure. A download is
# ffprobed for a real video stream (rule 14). A research post read here is marked as its
# handle's winner in the ledger, as the teardown's pick.
set -euo pipefail

[ $# -ge 2 ] || { echo "usage: $0 <slug> <source> [start-seconds] [length-seconds]" >&2; exit 2; }
SLUG=$1; SRC_ARG=${2%/}; SS=${3:-0}; LEN=${4:-}
HERE="$(cd "$(dirname "$0")" && pwd)"
PROJ="$(cd "$HERE/../.." && pwd)"
case "$SRC_ARG" in /*) SRC=$SRC_ARG ;; *) SRC="$PROJ/$SRC_ARG" ;; esac
[ -e "$SRC" ] || { echo "no such source: $SRC_ARG" >&2; exit 1; }

ORIGIN=file; POSTDIR=""; POST_ID=""; HANDLE=""; PROJECT=""; APP=""
if [ -d "$SRC" ]; then
  POSTDIR=$SRC
  POST_ID=$(basename "$SRC")
  HANDLE=$(basename "$(dirname "$SRC")")
  REL=${SRC#"$PROJ"/}
  case "$REL" in
    research/*) ORIGIN=research
                PROJECT=$(cut -d/ -f2 <<<"$REL"); APP=$(cut -d/ -f3 <<<"$REL") ;;
    apps/*/niche/batches/*) ORIGIN=niche ;;
  esac
  # RULE 10: a photo post is a fact about the post, not about what downloaded. posts.json of
  # the handle (research) or post.json of the post (a batch) knows.
  SLIDES=$(python3 - "$SRC" <<'SLIDES'
import json, os, sys
p = sys.argv[1]
pid = os.path.basename(p)
n = 0
pj = os.path.join(p, "post.json")
if os.path.exists(pj):
    n = len(json.load(open(pj)).get("images") or [])
ps = os.path.join(os.path.dirname(p), "posts.json")
if not n and os.path.exists(ps):
    for r in json.load(open(ps)):
        if isinstance(r, dict) and str(r.get("id")) == pid:
            n = len(r.get("images") or [])
            break
print(n)
SLIDES
)
  if [ "${SLIDES:-0}" -gt 0 ]; then
    echo "$POST_ID is a photo post: $SLIDES slides, no video. There is nothing to read." >&2
    echo "Pick a video post, or plan the video from the teardown (video-plan) with no Recreate." >&2
    exit 1
  fi
  VIDEO="$SRC/video.mp4"
  [ -s "$VIDEO" ] || { echo "no video.mp4 in $SRC_ARG -- fetch the post first (the harvest, or niche-fetch)" >&2; exit 1; }
else
  VIDEO=$SRC
fi

# RULE 14: never trust an extension. A real video stream, or nothing.
CODEC=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name -of csv=p=0 "$VIDEO" 2>/dev/null || true)
[ -n "$CODEC" ] || { echo "$VIDEO has no video stream: it is not a video (rule 14)" >&2; exit 1; }

KEY=$(python3 "$HERE/reading.py" key "$SRC")
DIR="$PROJ/apps/$SLUG/niche/video/readings/$KEY"
mkdir -p "$DIR"

DURATION=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$VIDEO")
if [ -z "$LEN" ]; then
  LEN=$(python3 -c "import sys; print(f'{min(float(sys.argv[1]) - float(sys.argv[2]), 60):.3f}')" "$DURATION" "$SS")
  python3 -c "import sys; sys.exit(0 if float(sys.argv[1]) - float(sys.argv[2]) <= 60 else 1)" "$DURATION" "$SS" \
    || echo "NOTE: the source runs ${DURATION}s; reading the first 60 s from ${SS}s. Ask which range is recreated."
fi

python3 - "$DIR/source.json" "$ORIGIN" "$KEY" "$POST_ID" "$HANDLE" "${POSTDIR#"$PROJ"/}" "${VIDEO#"$PROJ"/}" \
  "$(python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$VIDEO")" \
  "$SS" "$LEN" <<'SOURCE'
import json, sys, time
out, origin, key, post_id, handle, post_dir, video, sha, ss, ln = sys.argv[1:11]
plat = key.split("-", 1)[0] if not key.startswith("file-") else None
json.dump({"origin": origin, "key": key, "platform": plat, "post_id": post_id or None,
           "handle": ("@" + handle.lstrip("@")) if handle else None, "post_dir": post_dir or None,
           "video": video, "sha256": sha, "range_s": [float(ss), round(float(ss) + float(ln), 3)],
           "read_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
          open(out, "w"), indent=2)
SOURCE

"$HERE/ingest.sh" "$VIDEO" "$DIR" "$SS" "$LEN"
if [ -s "$DIR/seg.wav" ]; then
  "$HERE/transcribe.sh" "$DIR"
else
  echo "no audio: no transcript and no pace (a silent reference)"
fi

if [ "$ORIGIN" = research ]; then
  python3 "$PROJ/scripts/state.py" handle-set "$PROJECT" "$APP" "$HANDLE" winner "$POST_ID" >/dev/null 2>&1 || true
  python3 "$PROJ/scripts/state.py" note "$PROJECT" "reference read = $APP @$HANDLE/$POST_ID ($KEY)" >/dev/null 2>&1 || true
fi

REL_DIR=${DIR#"$PROJ"/}
echo
echo "reading : $REL_DIR"
echo "next    : the watching layer -- scripts/supagen.py check --reading, else the supagen-setup skill;"
echo "          then scripts/reference/watch.sh $REL_DIR"
echo "          then breakdown.md and reading.json (the reference-read skill), and:"
echo "          python3 scripts/reference/reading.py check $REL_DIR/reading.json"
