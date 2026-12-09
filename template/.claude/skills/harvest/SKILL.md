---
name: harvest
description: Stage R3 — every creator the user confirmed, in one run. Per creator, the 10 most popular posts first; a creator under the bar (10k views or 100 likes on none of them) stops there and shows in the Atlas as "below the bar". Above it, the 10 latest posts too, every cover, the promotional posts found from the caption and the cover, and the real video or slides of each. About a cent a creator. The read of the top posts and their hooks is the teardown step (R4).
---

# Stage R3 — harvest

    scripts/harvest.sh <project>                          # every confirmed creator of every app
    scripts/harvest.sh <project> <app> [handle,...|--all] # one app, or some creators

One run for all confirmed creators, one creator at a time, one app after another. There
are no passes. A creator already harvested is skipped, so a re-run only does what is left.

## Only the creators the user checked

The harvest takes only the handles the user confirmed in the `network` skill's check
(`scripts/state.py checked`). An unchecked handle is skipped with a note, and the run
prints how many wait: run `scripts/state.py to-check <project>` and do the check first. A
creator already harvested under another app is copied from that app's folder, at no cost.

## What it does, per creator

1. **The 10 most popular posts** (the profile scraper's `profileSorting: "popular"`, the
   most liked first; see the fallback chain below). **The bar:** at least one of them has 10k views or 100 likes
   (`BAR_VIEWS`, `BAR_LIKES` to change it). A creator below the bar stops here: its
   `posts.json` is those 10 posts, the ledger says `bar below`, and nothing else is
   downloaded, no cover and no media. The Atlas still shows it, with those posts and
   their numbers, marked **below the bar**, so the user sees every creator of the app.
2. **The 10 latest posts** (pinned posts left out), for a creator above the bar.
   `posts.json` is the union, up to 20 posts. Every cover is downloaded now: the urls
   expire (rule 12).
3. **The promotional posts** among them, into `promo.tsv`, with what showed it:
   - `caption`: the caption or a hashtag names the app. Free.
   - `cover`: one headless read of all the covers writes `promo-covers.tsv`, a yes or no
     per cover with the words that decided it. Only the app under study counts; another
     app on a cover (Canva, CapCut) is a no.
4. **The real content of every promotional post** in `<handle>/<post-id>/`: `video.mp4`
   (ffprobed), or every slide of a slideshow as `slide-NN.jpg`. Free. When a media link
   fails, the post is asked for again with fresh links and the download is tried once
   more: litescrape ($0.00015), then ScrapeCreators ($0.00188).

**The fallback chain** (`scripts/monid.sh` `user_posts`). When the profile scraper keeps
failing (an error page after its retries) or finds no posts, the next endpoint answers,
and the run says so in one line ("@h popular posts: apidojo keeps failing; moving on to
scrapecreators"). The popular posts: apidojo, then ScrapeCreators (`sort_by popular`,
$0.00188), then TikHub ($0.001: it cannot sort, so its latest 35 posts are sorted by
likes). The latest posts: apidojo, then TikHub, then ScrapeCreators. Every endpoint writes
the same rows (`scripts/search_norm.py`), with the media links; the raw answers stay in
`<handle>/.raw/`. A run Monid made is always collected, never paid twice. The bill is the
cost Monid reports.

## Before you run it

State the bill in one message, for the confirmed creators not harvested yet: about **one
cent a creator** — 20 posts × $0.00045 = $0.009 above the bar, half that below it. So 20
creators are at most $0.18. (Monid lists
the scraper at $0.0003 a post in Dec 2026; the kit counts $0.00045.) Get one yes on that
number, not one for each app or creator.

It is a long serial job: two Monid calls a creator, the covers, a headless read, the media
downloads. **Start it in the background** and wait for the notification. Do not run two
copies of the harvest to go faster; see rule 13.

## The Atlas follows it

When the harvest starts, send the open Atlas to All Posts, and keep it there while the
harvest runs:

    scripts/atlas.sh --open "/posts?app=<project>"

All Posts shows posts only from the harvest on: the R1 and R2 searches never put a post
there. The page fills as each creator lands.

**The niche during the harvest.** The niche work goes on beside the harvest, at the same time (the
`network` skill, § The niche search starts too; rule 13: the Monid lock gives each script a turn).
When niche results land during the harvest (a fetched batch, or a read), say in one line
what landed, and leave the Atlas on All Posts. The niche page opens only once, at the
handoff (`niche-search` § Finish).

The harvest only writes its files as it goes; it does not call the Atlas. The live Atlas
watches `research/` and the page refreshes by itself as each creator lands, so every
app's network fills in, with the media of its promotional posts. No re-index is needed
while the Atlas runs (the `atlas` skill, § The live Atlas).

## What it produces, per creator, in `research/<project>/<app>/<handle>/`

    popular.json        the 10 most popular posts, as Monid returned them
    latest.json         the 10 latest (above the bar only)
    posts.json          the union, newest first: the Atlas's spine (rank 1 = covers/001.jpg)
    index.tsv           rank, id, numbers, date, kind, from (popular|latest|both),
                        caption_names_app, caption
    covers/NNN.jpg      every cover (above the bar only)
    promo-covers.tsv    the cover read
    promo.tsv           the promotional posts: rank, id, kind, views, likes, found_by, evidence
    <post-id>/          video.mp4 or slide-NN.jpg of each promotional post

With no `claude` CLI on PATH, the cover read is yours: the script writes `promo.todo`
with the exact instructions. Read the covers, write `promo-covers.tsv` as it says, and
re-run the same command. Until then the captions decide alone.

A creator harvested by the older harvest (a `posts.json` and no `popular.json`) is kept
as it is. To harvest it again, move its folder away first.

## Finish

    scripts/state.py set <project> harvest done

Report per app: the creators harvested, how many are below the bar, the promotional posts
found (and how: caption, cover), the media downloaded, and the computed spend. Then run
the `teardown` skill: it reads each app's top promotional posts across all its creators.
Say in the same message that the user can name creators to include in that read; do not
wait for an answer.
