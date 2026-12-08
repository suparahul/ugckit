#!/usr/bin/env bash
# The real content of one post, into <handle-dir>/<post-id>/. Sourced after monid.sh
# (it uses fetch_cdn, to_jpg and verify_video). Used by harvest.sh (every promotional
# post) and deepen.sh (a post whose media is not on disk yet). Costs no Monid.
#
#   pull_post <posts.json> <handle-dir> <post-id>
#
# A video post -> video.mp4, from the signed CDN link (RULE 11), ffprobed (RULE 14).
# A photo post -> every slide as slide-NN.jpg, from the images array. RULE 10: the
# video.url of a photo post is the sound, never the slides.
# Resumable: a file on disk is not fetched again. Returns 1 when nothing landed.

pull_post() {
  local json="$1" hdir="$2" id="$3" P facts kind vurl imgs n i u s
  P="$hdir/$id"
  facts=$(python3 - "$json" "$id" <<'PY'
import json, sys
rows = [r for r in json.load(open(sys.argv[1])) if isinstance(r, dict)]
r = next((r for r in rows if str(r.get("id")) == sys.argv[2]), None)
if r is None:
    sys.exit(1)
imgs = [i.get("url") for i in (r.get("images") or []) if isinstance(i, dict) and i.get("url")]
print("photo" if imgs else "video")
print(((r.get("video") or {}).get("url")) or "")
print("\x1f".join(imgs))
PY
) || { echo "     $id: not in $(basename "$json")" >&2; return 1; }
  kind=$(printf '%s\n' "$facts" | sed -n 1p)
  vurl=$(printf '%s\n' "$facts" | sed -n 2p)
  imgs=$(printf '%s\n' "$facts" | sed -n 3p)
  mkdir -p "$P"
  if [ "$kind" = "photo" ]; then
    i=0
    local OLDIFS=$IFS; IFS=$'\x1f'
    for u in $imgs; do
      i=$((i + 1))
      s=$(printf '%s/slide-%02d' "$P" "$i")
      [ -s "$s.jpg" ] && continue
      if fetch_cdn "$u" "$s.src"; then to_jpg "$s.src" "$s.jpg" 1080 || true; fi
      rm -f "$s.src"
    done
    IFS=$OLDIFS
    n=$(ls "$P"/slide-*.jpg 2>/dev/null | wc -l | tr -d ' ' || true)
    echo "     $id  slideshow: ${n:-0} of $i slides"
    [ "${n:-0}" -gt 0 ] || { echo "     no slides downloaded -- the image urls have expired (RULE 12)"; return 1; }
  else
    if [ ! -s "$P/video.mp4" ]; then
      fetch_cdn "$vurl" "$P/video.mp4" || { echo "     $id  video: download failed"; return 1; }
    fi
    verify_video "$P/video.mp4" || return 1
    echo "     $id  video.mp4"
  fi
  return 0
}
