"""One row format for every endpoint of a fallback chain (monid.sh: post_search,
photo_search, general_search, account_search, profile_lookup).

Each chain writes the shape its readers already know, whatever endpoint answered:

    posts     the post search: a list of apidojo-shaped rows (research_rows.py reads it
              as it is): id, title, hashtags [{name}], views, likes, comments, shares,
              bookmarks, uploadedAt, uploadedAtFormatted, postPage, channel {username,
              name, followers, bio}, song {title, artist}, video {cover}, images [{url}],
              slideshow, source
    photo     one page of the slideshow search, in the Photo tab's shape
              ({"item_list": [...], "has_more", "cursor"}): research_rows.py, niche-stats.py,
              niche-import.sh and the Atlas's niche page read it as they read the Photo tab
    general   one page of the niche search's general door, in TikHub's shape
              ({"data": [{"aweme_info": ...}], "has_more", "cursor"})
    accounts  the account search: {"results": [{username, display_name, follower_count,
              video_count, bio}]}, everyinfra's shape (bio when the endpoint gives it)
    profile   one profile: {"user": {uniqueId, nickname, signature, followerCount}}, the
              shape of litescrape (network.sh reads "signature"); {"missing": true} stays

The raw answers stay in .raw/ beside the file, so a normalised file can be made again.

    search_norm.py posts <endpoint-tag> <max> <out> <raw> [<raw> ...]   prints the row count
    search_norm.py page <kind> <endpoint-tag> <raw> [<out>]              prints "<items> <more> <next>"
    search_norm.py accounts|profile <endpoint-tag> <raw> <out>          prints the row count
"""
import datetime, json, os, re, sys


def load(path):
    try:
        d = json.loads(open(path, encoding="utf-8").read(), strict=False)
    except Exception:
        return None
    # Some providers wrap the answer once more ({"code": 0, "data": {...}}).
    if isinstance(d, dict) and isinstance(d.get("data"), dict) and not any(
            k in d for k in ("search_item_list", "item_list", "items", "results", "user_list", "users", "posts")):
        inner = d["data"]
        if any(k in inner for k in ("search_item_list", "item_list", "items", "aweme_list", "posts", "users", "videos", "user", "results")):
            return inner
    return d


def iso(ts):
    try:
        return datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    except Exception:
        return ""


def epoch(v):
    """An epoch from an epoch or an ISO date."""
    if v in (None, ""):
        return 0
    try:
        return int(float(v))
    except Exception:
        pass
    try:
        return int(datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp())
    except Exception:
        return 0


def num(v):
    try:
        return int(float(v or 0))
    except Exception:
        return 0


def first_url(o):
    if isinstance(o, dict):
        ul = o.get("url_list") or o.get("urlList")
        if ul:
            return ul[0]
        return o.get("url") or o.get("image") or o.get("imageURL") and first_url(o.get("imageURL"))
    if isinstance(o, str):
        return o
    return None


# ---------------------------------------------------------------- posts


def aweme_row(a, src):
    """A TikTok app post (aweme: TikHub, ScrapeCreators) as an apidojo-shaped row."""
    st = a.get("statistics") or {}
    au = a.get("author") or {}
    i = str(a.get("aweme_id") or a.get("id") or "")
    u = au.get("unique_id") or au.get("uniqueId") or ""
    imgs = [first_url(im.get("display_image") or im.get("thumbnail") or im) for im in
            ((a.get("image_post_info") or {}).get("images") or [])]
    imgs = [{"url": x} for x in imgs if x]
    music = a.get("music") or {}
    ts = a.get("create_time")
    slideshow = bool(imgs) or a.get("aweme_type") in (150, "150")
    return {
        "id": i,
        "title": a.get("desc") or "",
        "hashtags": [{"name": t.get("hashtag_name")} for t in a.get("text_extra") or [] if t.get("hashtag_name")],
        "views": num(st.get("play_count")), "likes": num(st.get("digg_count")),
        "comments": num(st.get("comment_count")), "shares": num(st.get("share_count")),
        "bookmarks": num(st.get("collect_count")),
        "uploadedAt": epoch(ts), "uploadedAtFormatted": iso(ts),
        "postPage": f"https://www.tiktok.com/@{u}/{'photo' if slideshow else 'video'}/{i}" if u else (a.get("url") or ""),
        "channel": {"username": u, "name": au.get("nickname") or "",
                    "followers": au.get("follower_count") or "", "bio": au.get("signature") or ""},
        "song": {"title": music.get("title") or "", "artist": music.get("author") or music.get("authorName") or ""},
        "video": {"cover": first_url((a.get("video") or {}).get("cover") or (a.get("video") or {}).get("origin_cover"))},
        "images": imgs,
        "slideshow": slideshow,
        "source": src,
    }


def awemes(d):
    """The posts of one search page, from any of the aweme shapes."""
    if not isinstance(d, dict):
        return []
    out = []
    for x in d.get("search_item_list") or d.get("items") or d.get("aweme_list") or d.get("data") or []:
        if not isinstance(x, dict):
            continue
        a = x.get("aweme_info") if isinstance(x.get("aweme_info"), dict) else x
        if a.get("aweme_id") or a.get("id"):
            out.append(a)
    return out


def post_rows(src, raws):
    rows = []
    for p in raws:
        d = load(p)
        if src == "apidojo":
            rows += [dict(r, source=r.get("source") or "apidojo") for r in (d or []) if isinstance(r, dict) and r.get("id")] if isinstance(d, list) else []
            continue
        rows += [aweme_row(a, src) for a in awemes(d)]
    return rows


# ---------------------------------------------------------------- pages


def page_facts(kind, src, d):
    """(items, more, next) of one raw page: next is the next page's offset or cursor, or -."""
    if not isinstance(d, dict):
        return 0, 0, "-"
    if src == "anyapi":
        dd = d.get("data") if isinstance(d.get("data"), dict) else d
        n = len(dd.get("posts") or dd.get("videos") or dd.get("users") or [])
        cur = dd.get("nextCursor")
        return n, 1 if cur else 0, cur or "-"
    if kind == "photo" and src == "tikhub":
        n = len(d.get("item_list") or [])
        return n, 1 if d.get("has_more") in (1, True, "1") else 0, d.get("cursor") or "-"
    n = len(awemes(d))
    cur = d.get("cursor")
    more = d.get("has_more")
    if more is None:
        more = 1 if cur not in (None, "", 0, "0") and n else 0
    return n, 1 if more in (1, True, "1") else 0, cur if cur not in (None, "") else "-"


def anyapi_photo_item(p):
    """An anyapi photo post as a Photo tab item."""
    imgs = p.get("images") or []
    urls = [first_url(x) for x in imgs]
    tags = p.get("hashtags") or []
    tags = [t if isinstance(t, str) else (t or {}).get("name") or "" for t in tags]
    return {
        "id": str(p.get("id") or ""),
        "desc": p.get("caption") or p.get("title") or "",
        "createTime": epoch(p.get("createdUtc") or p.get("createTime")),
        "author": {"uniqueId": p.get("author") or "", "nickname": p.get("authorName") or "", "signature": ""},
        "authorStats": {"followerCount": p.get("authorFollowers") or ""},
        "stats": {"playCount": num(p.get("views")), "diggCount": num(p.get("likes")),
                  "commentCount": num(p.get("comments")), "shareCount": num(p.get("shares")),
                  "collectCount": num(p.get("saves"))},
        "music": {"title": p.get("soundTitle") or "", "authorName": p.get("soundAuthor") or ""},
        "textExtra": [{"hashtagName": t.lstrip("#")} for t in tags if t],
        "imagePost": {"images": [{"imageURL": {"urlList": [u]}} for u in urls if u]},
    }


def photo_page(src, d):
    if src == "anyapi":
        dd = d.get("data") if isinstance(d.get("data"), dict) else d
        items = [anyapi_photo_item(p) for p in dd.get("posts") or [] if isinstance(p, dict) and p.get("id")]
        cur = dd.get("nextCursor")
        return {"item_list": items, "has_more": 1 if cur else 0, "cursor": cur or "", "source": src}
    return d


def general_page(src, d):
    if src == "scrapecreators":
        data = []
        for a in awemes(d):
            a = dict(a)
            a.setdefault("aweme_id", str(a.get("id") or ""))
            a["create_time"] = epoch(a.get("create_time")) or 0
            data.append({"aweme_info": a})
        cur = d.get("cursor")
        return {"data": data, "has_more": 1 if cur and data else 0, "cursor": cur or 0, "source": src}
    return d


# ---------------------------------------------------------------- accounts, profiles


def account_rows(src, d):
    if not isinstance(d, dict):
        return []
    if src == "everyinfra":
        return d.get("results") or []
    if src == "anyapi":
        dd = d.get("data") if isinstance(d.get("data"), dict) else d
        return [{"username": u.get("handle") or "", "display_name": u.get("nickname") or "",
                 "follower_count": u.get("followers"), "video_count": u.get("videos"),
                 "bio": u.get("bio") or ""} for u in dd.get("users") or [] if isinstance(u, dict)]
    out = []
    for x in d.get("user_list") or d.get("users") or []:
        u = (x or {}).get("user_info") or x or {}
        out.append({"username": u.get("unique_id") or "", "display_name": u.get("nickname") or "",
                    "follower_count": u.get("follower_count"), "video_count": u.get("aweme_count"),
                    "bio": u.get("signature") or ""})
    return out


def profile_of(src, d):
    if not isinstance(d, dict):
        return None
    if d.get("missing"):
        return {"missing": True}
    if src == "litescrape":
        return d
    if src == "crawl4ai":
        rows = d.get("rows") or d.get("data") or d.get("results") or [d]
        r = rows[0] if isinstance(rows, list) and rows else (rows if isinstance(rows, dict) else {})
        if not r.get("username"):
            return {"missing": True}
        return {"user": {"uniqueId": r.get("username") or "", "nickname": r.get("nickname") or "",
                         "signature": r.get("bio") or "", "followerCount": r.get("followers")}, "source": src}
    dd = d.get("data") if isinstance(d.get("data"), dict) else d
    if not (dd.get("handle") or dd.get("userId")):
        return {"missing": True}
    return {"user": {"uniqueId": dd.get("handle") or "", "nickname": dd.get("displayName") or "",
                     "signature": dd.get("bio") or "", "followerCount": dd.get("followers")}, "source": src}


def write(out, obj):
    tmp = out + ".norm"
    json.dump(obj, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
    os.replace(tmp, out)


def main(a):
    if a[0] == "posts":
        src, cap, out, raws = a[1], int(a[2]), a[3], a[4:]
        rows, seen = [], set()
        for r in post_rows(src, raws):
            if r["id"] and r["id"] not in seen:
                seen.add(r["id"]); rows.append(r)
        write(out, rows[:cap])
        print(len(rows[:cap]))
    elif a[0] == "page":
        kind, src, raw = a[1], a[2], a[3]
        d = load(raw)
        n, more, nxt = page_facts(kind, src, d)
        if len(a) > 4:
            write(a[4], (photo_page if kind == "photo" else general_page)(src, d if isinstance(d, dict) else {}))
        print(n, more, re.sub(r"\s", "", str(nxt)) or "-")
    elif a[0] == "accounts":
        rows = account_rows(a[1], load(a[2]))
        write(a[3], {"results": rows, "source": a[1]})
        print(len(rows))
    elif a[0] == "profile":
        p = profile_of(a[1], load(a[2]))
        if p is None:
            sys.exit(1)
        write(a[3], p)
        print(0 if p.get("missing") else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
