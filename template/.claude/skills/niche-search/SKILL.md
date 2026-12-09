---
name: niche-search
description: Phase 4, first step — the automated niche search. Two TikTok doors per keyword through Monid, the Photo tab door for slideshows and the general search door for recent posts. TikTok only: there is no Instagram niche search for now. Writes the search log and the covers under apps/<slug>/niche/, rebuilds the niche page. Small before the user's first cleanup (1 page a door, $0.003 a keyword on TikTok); full depth once niche/CLEANUP.md exists (5 pages a door, about $0.015 a keyword).
---

# Phase 4 — the niche search

    scripts/niche-search.sh <slug> "<keyword>" ["<keyword>" ...]
    GENERAL_TIME=30 DOORS=photo,general                        (the defaults)
    scripts/niche-import.sh <slug>     free: the covers not on disk yet, and the niche page again

**When it runs.** It starts at the same time as the promoter search (R2), on the user's
yes on the app list, and runs beside it. Both scripts run at once: the Monid lock passes
their calls one at a time and gives each script a turn (rule 13; the `network` skill,
§ The niche search starts too). Its keywords are asked in the same message as the app
list (the `apps` skill, § The user confirms the app list). It
does not wait for the teardowns or `apps-learnings`. It also runs again later, at the
weekly refresh.

**The depth follows the user's cleanup.** Before `apps/<slug>/niche/CLEANUP.md` exists,
the search is small: 1 page of the Photo tab and 1 page of the general search per keyword.
That is enough posts for the user's first marks on the
niche page, and it costs little. Once `CLEANUP.md` exists, every later search uses the
full depth, 5 pages a door, and the `niche-curate` skill cleans the results by its rules
(§ Finish). The script chooses the depth by itself; do not set `PAGES` before the first
cleanup.

**The Atlas.** The promoter search keeps the Atlas on its flat view. When you give the
user an update about the niche (the run ended, the posts and winners in one or two
lines), send the Atlas to the niche page so they can look:
`scripts/atlas.sh --open "/app/<slug>/niche"`. During the harvest, use the short look
instead (`--for 20`, the `harvest` skill, § The Atlas follows it).

It gives the spread of the niche: what exists, sorted by views, slideshows and videos.
It does not say what wins now; the scroll does that (`niche-hunt`). Say that in one
sentence when it finishes.

## The keywords

Two or three, proposed by you from two sources only: the competitor app search (R1) and
the app file. From R1, the hashtags and terms it already found: the hashtags of
`research/<slug>/scan.tsv` and of `handles.tsv`, and the niche words in its searched
keywords. From `apps/<slug>/APP.md`, the niche phrase. Do not wait for the teardowns or
`apps-learnings` to choose them. Use the hashtags the niche's posts carry, in hashtag form
without the `#` (`cattips`, `catmom`), not the "app" phrases of phase 3. Show the list
with its cost and wait for a yes; the first time, in the message with the app list.

## The doors, and what each costs

| Door | Monid call | Use it for | Returns | Cost |
|---|---|---|---|---|
| Photo tab | `tikhub /api/v1/tiktok/web/fetch_search_photo`, 20 a page, `PAGES` pages | slideshows (photo posts) | slideshows only, every slide's url, full counts including saves | $0.0015 a page; $0.0015 a keyword small, up to $0.0075 full |
| General search | `tikhub /api/v1/tiktok/app/v3/fetch_general_search_result`, `sort_type` 1 (most likes), `publish_time` 30, count 20, `PAGES` pages | recent videos, sorted | mostly videos (a rare slideshow: `aweme_type` 150), full counts including saves | $0.0015 a page; $0.0015 a keyword small, up to $0.0075 full |

The figure to say, computed at $0.0015 a page:

| Search | Cost |
|---|---|
| Small (no `CLEANUP.md` yet), three keywords | $0.009 (6 pages) |
| Full (`CLEANUP.md` exists), two keywords | about $0.03 (up to 20 pages) |

Do not ask about Instagram and do not offer an Instagram niche search: the niche search
is TikTok only for now. If the user asks for one, say that it is not available.

Say the figure, wait for the yes, then run it in the background. Its calls go one at a
time through the Monid lock, in turns with the promoter search when both run (rule 13).

Three facts about the general search door: `publish_time` and `sort_type` are applied on
the server; pages overlap a little (de-duplicate by id), and the next page's `offset` is
the previous page's `cursor`, not `offset + count`.

The Photo tab door is also the slideshow search of R1 and R2 (`apps.sh`, `network.sh`).
It was compared with `anyapi /tiktok.search_photos` in Dec 2026 on three cat care
keywords: the same Photo tab (18 to 19 of TikHub's 20 posts also in anyapi's 30), the
same share of recent posts, and TikHub cheaper per post. TikHub stays.

Three facts about the Photo tab door, so you do not look for parameters it does not
have: there is no sort and no date filter (both are local; extra params are ignored;
a slideshow older than twelve months is dropped when the search is read, on the niche
page, in `niche-stats.py` and in the cover import, as in R1 and R2);
most of the tab is older than 90 days (about 10 recent posts per 100); TikTok
spell-corrects the keyword and the script records the corrected phrase in the log.

## What it writes

`apps/<slug>/niche/NICHE.md` (the keywords, the doors, the search log with one row
per call and its cost), `searches/photo.<kw>.p<N>.json`, `searches/general.<kw>.p<N>.json`,
`covers/<postId>.jpg` (the first slide of every slideshow, the cover of every video),
fetched now because the urls expire (rule 12), and `atlas/data/niche-<slug>.json`. A file
that exists and parses is reused for free, so a killed run resumes.

Search pages that landed by another road (a page pulled by hand, an apidojo
`searches/<kw>.<WINDOW>.json`) are read by the niche page as they are:
run `scripts/niche-import.sh <slug>` for their covers and the page, at no cost.

## What wins

The niche page marks the winners: 50,000 views or more and saves per view at the median
of the TikTok slideshows over 50,000 views. The rule is in `atlas/lib/niche-win.ts`.

## Finish

Report: keywords, pages, results per door (slideshows, videos, handles), how many are from the last 90 days, the computed spend, and
the covers that could not be fetched.
If `apps/<slug>/niche/CLEANUP.md` exists (the user's cleanup rules), run the
`niche-curate` skill now, without asking: the new posts are marked by those rules, so only
the relevant ones stay on the page. If it does not, this was the small first search: say
in one line that the user can mark sample posts on the page (Edit marks: Rule out,
Study) and ask for a cleanup. After that cleanup, the next search runs at full depth.
Open http://localhost:3210/app/<slug>/niche. Then run the `niche-hunt` skill: the
recipe, or the hand-in if the user already has links.
