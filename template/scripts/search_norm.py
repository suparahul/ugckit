"""One row format for every endpoint of a fallback chain (monid.sh: post_search,
photo_search, general_search, account_search, profile_lookup, user_posts, post_detail,
comments_read, hashtag_info).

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
    posts_of  a creator's posts (user_posts): apidojo-shaped rows, with video {cover, url,
              duration} and images [{url}], the media links the harvest downloads
    post_one  one post by its link (post_detail): a list of one apidojo-shaped row
    comments_of  one post's comments (comments_read): {"comments": [...], "total"}, TikTok's
              comment shape (text, digg_count, user.unique_id, reply_comment)
    hashtag   one tag's size (hashtag_info): TikHub's {"challenge_list": [{"challenge_info":
              {cha_name, view_count, user_count}}]}; prints 1 only for an exact name match

The raw answers stay in .raw/ beside the file, so a normalised file can be made again.

    search_norm.py posts <endpoint-tag> <max> <out> <raw> [<raw> ...]   prints the row count
    search_norm.py page <kind> <endpoint-tag> <raw> [<out>]              prints "<items> <more> <next>"
    search_norm.py accounts|profile <endpoint-tag> <raw> <out>          prints the row count
    search_norm.py posts_of|post_one|comments_of|hashtag <endpoint-tag> <raw> <out>   the same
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


def video_of(v):
    """The cover, the playable link and the length (s) of an aweme's video."""
    dur = v.get("duration") or 0
    dur = round(dur / 1000) if dur and dur > 1000 else dur
    return {"cover": first_url(v.get("cover") or v.get("origin_cover")),
            "url": first_url(v.get("play_addr") or v.get("download_addr") or v.get("download_no_watermark_addr")),
            "duration": dur}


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
        "video": video_of(a.get("video") or {}),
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
        rows += [aweme_row(a, src) for a in awemes(d)
                 if not (os.environ.get("NOPIN") == "1" and a.get("is_top") in (1, True, "1"))]
    return rows


def web_row(it, src):
    """A TikTok web post (itemStruct: litescrape) as an apidojo-shaped row."""
    st = it.get("statsV2") or it.get("stats") or {}
    au = it.get("author") or {}
    ast = it.get("authorStatsV2") or it.get("authorStats") or {}
    v = it.get("video") or {}
    mu = it.get("music") or {}
    i, u = str(it.get("id") or ""), au.get("uniqueId") or ""
    imgs = [first_url(im.get("imageURL") or im) for im in ((it.get("imagePost") or {}).get("images") or [])]
    imgs = [{"url": x} for x in imgs if x]
    tags = [t.get("hashtagName") for t in it.get("textExtra") or [] if t.get("hashtagName")] \
        or [c.get("title") for c in it.get("challenges") or [] if c.get("title")]
    ts = it.get("createTime")
    return {
        "id": i, "title": it.get("desc") or "", "hashtags": [{"name": t} for t in tags],
        "views": num(st.get("playCount")), "likes": num(st.get("diggCount")),
        "comments": num(st.get("commentCount")), "shares": num(st.get("shareCount")),
        "bookmarks": num(st.get("collectCount")),
        "uploadedAt": epoch(ts), "uploadedAtFormatted": iso(epoch(ts)),
        "postPage": f"https://www.tiktok.com/@{u}/{'photo' if imgs else 'video'}/{i}" if u else "",
        "channel": {"username": u, "name": au.get("nickname") or "",
                    "followers": num(ast.get("followerCount")) or "", "bio": au.get("signature") or ""},
        "song": {"title": mu.get("title") or "", "artist": mu.get("authorName") or ""},
        "video": {"cover": first_url(v.get("cover") or v.get("originCover")),
                  "url": first_url(v.get("playAddr") or v.get("downloadAddr")), "duration": v.get("duration") or 0},
        "images": imgs, "slideshow": bool(imgs), "source": src,
    }


def one_post(src, d):
    """The one post of a post-detail answer (post_detail), as a list of one row, or []."""
    if not isinstance(d, dict):
        return []
    inner = d.get("data") if isinstance(d.get("data"), dict) else {}
    if src == "litescrape":
        it = None
        for x in (d, inner):
            it = it or x.get("item") or (x.get("itemInfo") or {}).get("itemStruct")
        return [web_row(it, src)] if isinstance(it, dict) and it.get("id") else []
    a = d.get("aweme_detail") or inner.get("aweme_detail")
    if not isinstance(a, dict):
        a = (awemes(d) or [None])[0]
    return [aweme_row(a, src)] if isinstance(a, dict) else []


def comments_of(src, d):
    """The comments of one post in TikTok's comment shape, and the total."""
    if src == "scraptik":
        pages = d if isinstance(d, list) else [d]
        out = [c for pg in pages if isinstance(pg, dict) for c in pg.get("comments") or []]
        total = pages[0].get("total") if pages and isinstance(pages[0], dict) else None
        return out, total
    if not isinstance(d, dict):
        return [], None
    dd = d.get("data") if isinstance(d.get("data"), dict) and "comments" in d["data"] else d
    if src == "anyapi":
        out = [{"cid": c.get("id"), "text": c.get("text") or "", "digg_count": num(c.get("likes")),
                "create_time": epoch(c.get("createdUtc")), "reply_comment_total": num(c.get("replies")),
                "user": {"unique_id": c.get("author") or "", "nickname": c.get("authorName") or ""}}
               for c in dd.get("comments") or [] if isinstance(c, dict)]
        return out, None
    return [c for c in dd.get("comments") or [] if isinstance(c, dict)], dd.get("total")


def hashtag_of(src, tag, d):
    """(found, the answer in TikHub's challenge_list shape) for one tag."""
    if src == "mrscraper":
        # {"summary": {"challengeInfo": {"challenge": {"title"}, "statsV2": {viewCount, videoCount}}}}
        ci = ((d or {}).get("summary") or d or {}).get("challengeInfo") or {} if isinstance(d, dict) else {}
        st = ci.get("statsV2") or ci.get("stats") or (ci.get("challenge") or {}).get("stats") or {}
        name = ((ci.get("challenge") or {}).get("title") or "").lower()
        views = num(st.get("viewCount"))
        found = views > 0 and name == tag
        info = {"cha_name": name, "view_count": views, "user_count": num(st.get("videoCount"))}
        return found, {"challenge_list": [{"challenge_info": info}] if views else [], "source": src}
    data = d.get("data") if isinstance(d, dict) and isinstance(d.get("data"), dict) else d
    lst = (data or {}).get("challenge_list") or [] if isinstance(data, dict) else []
    found = any(isinstance(c, dict) and ((c.get("challenge_info") or c).get("cha_name") or "").lower() == tag for c in lst)
    return found, d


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
    elif a[0] == "posts_of":
        rows, seen = [], set()
        for r in post_rows(a[1], [a[2]]):
            if r["id"] and r["id"] not in seen:
                seen.add(r["id"]); rows.append(r)
        if os.environ.get("UP_SORT") == "popular" and a[1] != "apidojo":
            rows.sort(key=lambda r: -(r.get("likes") or 0))   # TikHub's page is the latest posts
        rows = rows[:int(os.environ.get("UP_N") or 40)]
        write(a[3], rows)
        print(len(rows))
    elif a[0] == "post_one":
        rows = one_post(a[1], load(a[2]))
        write(a[3], rows)
        print(len(rows))
    elif a[0] == "comments_of":
        rows, total = comments_of(a[1], load(a[2]) if a[1] != "scraptik" else json.loads(open(a[2], encoding="utf-8").read(), strict=False))
        write(a[3], {"comments": rows, "total": total if total is not None else len(rows), "source": a[1]})
        print(len(rows))
    elif a[0] == "hashtag":
        found, obj = hashtag_of(a[1], (os.environ.get("HT_TAG") or "").lower(), load(a[2]))
        write(a[3], obj)
        print(1 if found else 0)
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
