---
name: harvest
description: Stage R3 — every creator the user confirmed, in one run. Per creator, the 10 most popular posts first; a creator under the bar (10k views or 1k likes on none of them) stops there and shows in the Atlas as "below the bar". Above it, the 10 latest posts too, every cover, the promotional posts found from the caption and the cover, and the real video or slides of each. About a cent a creator. The hooks are a separate action (scripts/hooks.sh).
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
   most liked first). **The bar:** at least one of them has 10k views or 1k likes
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
   (ffprobed), or every slide of a slideshow as `slide-NN.jpg`. Free.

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

**A short look at the niche.** The niche work goes on beside the harvest, at the same time (the
`network` skill, § The niche search starts too; rule 13: the Monid lock gives each script a turn). When the first niche results
land during the harvest (the niche search's posts, a fetched batch, or a read), take the
user to the niche page for a moment, then back, with one command:

    scripts/atlas.sh --open "/app/<project>/niche" --for 20

After 20 seconds the Atlas goes back to All Posts by itself, unless the user or you sent
it elsewhere in between. Say in one line what landed. Do it once, for the first niche
results of the harvest, not for each one.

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

## The hooks: a separate action

The verbatim on-screen hooks are not read in the harvest. They are read only for the
good performers: the promotional posts that clear the bar themselves (10k views or 1k
likes). When the user wants the hooks, or before the teardown:

    scripts/hooks.sh <project> [app] [handle,...]

It writes `hooks-NN.md` (batches of twelve covers, one headless read each) and
`HOOKS.md` per creator. **Verbatim**: original spelling, capitalisation, typos and emoji.
A tidied hook is a useless hook. With no `claude` CLI it writes `hooks.todo` for you to
read, as above. It costs no Monid.

## Finish

    scripts/state.py set <project> harvest done

Report per app: the creators harvested, how many are below the bar, the promotional posts
found (and how: caption, cover), the media downloaded, and the computed spend. Then ask
the user, in the Atlas or in chat, which creators to go deeper on: the `deepen` skill.
