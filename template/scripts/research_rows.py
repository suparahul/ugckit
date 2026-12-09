"""The rows of a research search file, in one shape, for R1 (apps.sh) and R2 (network.sh).

Two kinds of file sit in research/<project>/searches/ and research/<project>/<app>/searches/:

    <kw>.<WINDOW>.json   the post search (monid.sh post_search: TikHub's video search, or
                         its fallbacks ScrapeCreators and apidojo): a list of posts in
                         apidojo's shape, whatever endpoint answered (search_norm.py; the
                         row's "source" names it). WINDOW is LAST_SIX_MONTHS or THIS_MONTH
                         (ALL_TIME and LAST_THREE_MONTHS in projects from before 2026-12)
    photo.<kw>.p<N>.json the slideshow search (tikhub /api/v1/tiktok/web/fetch_search_photo,
                         the Photo tab, or its fallback anyapi /tiktok.search_photos in the
                         tab's shape), one file a page, up to 25 pages: {"item_list": [...]},
                         the same shape as the niche search's Photo tab door, so the niche
                         page reads it as it is

The raw answers of each endpoint stay in searches/.raw/; they are not read here.

rows(path) returns apidojo-shaped dicts for both: id, title, hashtags, views, likes,
comments, shares, bookmarks, uploadedAtFormatted, postPage, channel (username, name,
followers, bio), song (title, artist), slideshow. The Photo tab has no date filter on
the server, so its posts older than twelve months are dropped here (PHOTO_MAX_AGE_DAYS).
The post search keeps its own windows, the last six months and the last month. The
niche search reads the same cut for its Photo tab door (niche-stats.py, niche-import.sh,
atlas/scripts/build-niche.mjs).

    from research_rows import rows, stem_of
"""
import datetime, json, os, time

# The age cut of the slideshow search (the Photo tab), in R1, R2 and the niche search.
PHOTO_MAX_AGE_DAYS = 365


def _load(path):
    try:
        return json.loads(open(path, encoding="utf-8").read(), strict=False)
    except Exception:
        return None


def stem_of(path):
    """(keyword slug, window) of a search file: ('cat-app', 'LAST_SIX_MONTHS'), ('cat-app', 'PHOTO')."""
    stem = os.path.basename(path)[:-5]
    if stem.startswith("photo."):
        return stem.split(".")[1], "PHOTO"
    kw, _, rng = stem.rpartition(".")
    return kw, rng


def _photo_row(it, now):
    a = it.get("author") or {}
    st = it.get("statsV2") or it.get("stats") or {}
    n = lambda k: int(float(st.get(k) or (it.get("stats") or {}).get(k) or 0))
    ts = int(it.get("createTime") or 0)
    if ts and now - ts > PHOTO_MAX_AGE_DAYS * 86400:
        return None
    u = a.get("uniqueId") or ""
    music = it.get("music") or {}
    tags = [{"name": t.get("hashtagName")} for t in it.get("textExtra") or [] if t.get("hashtagName")]
    return {
        "id": str(it.get("id") or ""),
        "title": it.get("desc") or "",
        "hashtags": tags,
        "views": n("playCount"), "likes": n("diggCount"), "comments": n("commentCount"),
        "shares": n("shareCount"), "bookmarks": n("collectCount"),
        "uploadedAtFormatted": datetime.datetime.utcfromtimestamp(ts).isoformat() + "Z" if ts else "",
        "postPage": f"https://www.tiktok.com/@{u}/photo/{it.get('id')}" if u else "",
        "channel": {"username": u, "name": a.get("nickname") or "",
                    "followers": (it.get("authorStats") or {}).get("followerCount") or "",
                    "bio": a.get("signature") or ""},
        "song": {"title": music.get("title") or "", "artist": music.get("authorName") or ""},
        "slideshow": True,
    }


def rows(path, now=None):
    d = _load(path)
    if d is None:
        return []
    now = now or time.time()
    if os.path.basename(path).startswith("photo."):
        if isinstance(d, dict) and "item_list" not in d and isinstance(d.get("data"), dict):
            d = d["data"]
        items = d.get("item_list") if isinstance(d, dict) else None
        return [r for r in (_photo_row(it, now) for it in items or [] if isinstance(it, dict)) if r and r["id"]]
    if not isinstance(d, list):
        return []
    out = []
    for r in d:
        if isinstance(r, dict):
            r.setdefault("slideshow", bool(r.get("images")))
            out.append(r)
    return out
