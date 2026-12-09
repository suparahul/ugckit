---
name: network
description: Stage R2 — for each app, find the handles that really promote it and reject the false positives. Starts from the creators R1 already found, then searches only to find more (posts of the last six months and the last month, slideshows, accounts named after the app, bios), at most about seven cents a keyword. Ends with the user's check of the kept creators in chat; only the creators the user confirms go to the harvest. Starts on the user's yes on the app list, with a free run that fills the Atlas's flat view with every creator R1 found; the niche search starts at the same time and runs beside it (the Monid lock gives each script a turn).
---

# Stage R2 — network

    scripts/network.sh <project> <app> --free             # R1's creators only: free, no call
    scripts/network.sh <project> <app> ["<keyword>" ...]

Writes `research/<project>/<app>/candidates.tsv`: one row per handle with the evidence
columns. It runs only on an app the user confirmed (`state.py apps-confirmed`, the
`apps` skill, § The user confirms the app list); before that it stops, before any call.

## The start: every app at once, for free, and the Atlas on the flat view

On the user's yes on the app list, in the same turn:

1. **Fill every app's candidates from R1, for free.** For each confirmed app:

        scripts/network.sh <project> <app> --free

   No Monid call and no key: it reads R1's saved searches (§ Start from R1) and writes
   `candidates.tsv`. It takes seconds for all apps.
2. **Open the Atlas on its flat view:**

        scripts/atlas.sh --open "/atlas?app=<project>#handles"

   The handles table lists every creator found, for every app, with the numbers the
   searches saw (followers, posts found, the top post) and the state: found, kept · to
   check, to harvest (confirmed), rejected. All of them, not only the kept ones, so the
   user can click each handle through to its TikTok profile and explore. Each new
   finding joins the end of the table with a short fade as `candidates.tsv` or the
   ledger changes; the rows on screen stay still. Say so in one line.
3. **Start the niche search** (§ The niche search starts too).

The posts these searches find stay out of All Posts and every other page: they are on
disk for the decisions only. Posts show in All Posts from the harvest on.

Then take one app at a time for the paid searches below. When you start an app, the
flat view stays; `&brand=<app>` narrows it to that app if the user wants it.

## The niche search starts too, and runs beside this stage

The niche search (phase 4: `niche-search`, then `niche-hunt`, `niche-fetch`,
`niche-read`, `niche-curate`) starts at the same time as this stage, on the keywords the
user agreed with the app list (TikTok only). Its keywords come from R1 and the
app file; it does not wait for the teardowns. **Both scripts run at once.** The Monid
lock passes their calls one at a time and gives each script a turn (rule 13), so neither
waits for the other to finish and two calls never run together:

1. Right after the free runs above, start `niche-search.sh` in the background. It is the
   small first search (1 page a door) until the user's cleanup exists.
2. In the same turn, start the paid searches of the first app
   (`network.sh <project> <app> "<keyword>" ...`) in the background too.
3. While both run, do the free work of each: read every app's `candidates.tsv` and record
   your decisions (`state.py handle`, `state.py reject`); when the niche search ends, its
   finish (`niche-search` § Finish): the cleanup when `CLEANUP.md` exists, else the
   handoff, the one open of the niche page with the request for sample marks and the
   scroll links together.
4. Go on the same way, one app after another. A `niche-fetch` of the user's links can run
   beside an app's searches too. Never start a second copy of the same script.

**Short updates on both.** After each step of either, one or two lines in chat: the
promoters (app, creators found, kept, spend) or the niche (keywords, posts, winners,
spend). The Atlas stays on the flat view (`/atlas?app=<project>#handles`): a niche
update is chat only, because the niche page has nothing to show until the first small
search is done. The niche page opens once, at the handoff (`niche-search` § Finish).
After the handoff, send the Atlas back to the flat view at the next promoter update,
but not while the user is still marking or scrolling. Never send it while the user is
answering a question on the page they are on.

## Start from R1

The R1 searches already saved the posts and the creators that name each app. The script
reads them first, for free: every post in `research/<project>/searches/` whose caption,
hashtags, handle, display name, sound or bio names the app goes into `candidates.tsv`
with the source `r1`. Read those rows first. The searches below only find more.

No creator and no search is paid for twice:

- a keyword R1 already searched is copied from R1, not searched again;
- a bio read once is kept in `research/<project>/searches/profiles/` for every app;
- a creator already harvested under another app is copied by `harvest`, not scraped again.

With no keyword, the script runs the free R1 step, the account search on the app's
name and the bios. That is often enough for a small app: start there, and add keywords
when the network looks thin. With `--free`, it runs only the R1 step (§ The start).

## Keywords

The app's name in every form people write it, **the name first**: one word, two words,
`<name> app`, the hashtag. If the app has its own original sound, its sound page lists
every post that used it, named or not — pass the URL as a keyword and it is fetched as a
page:

    scripts/network.sh <project> <app> "stronger" "stronger app" "strongerapp" \
        "https://www.tiktok.com/music/original-sound-123456"

## What each keyword runs, and what it costs

| Search | Monid call | Cost |
|---|---|---|
| Posts, the last six months and the last month (no all-time search) | `tikhub /api/v1/tiktok/app/v3/fetch_video_search_result`, most liked first, the window on the server (`publish_time` 180 and 30), 40 posts each in 2-3 pages of 20. Fallbacks: `scrapecreators /tiktok/search-keyword` (pages of 30), then `apify /apidojo/tiktok-scraper` (40 results) | $0.001 a page: about $0.006 a keyword. A fallback: $0.0038 (ScrapeCreators) or up to $0.018 (apidojo) a window |
| Slideshows, beside the posts | `tikhub /api/v1/tiktok/web/fetch_search_photo`, the Photo tab, paged on to 25 pages of 20 (500 posts) or until the tab has no more (`PHOTO_PAGES` changes the depth); R1's pages of the same keyword are copied free. No date filter on the server: posts older than twelve months are dropped when read. `PHOTO=0` skips it. Fallback: `anyapi /tiktok.search_photos` | $0.0015 a page, at most $0.0375 a keyword (anyapi: at most $0.0018 a page) |
| Accounts named after the app, once per run | `everyinfra /tiktok/user_search` on the first keyword (`ACCOUNT_QUERY` to change it), up to 20 accounts. Fallbacks: `anyapi /tiktok.search_users`, then `scrapecreators /tiktok/search-users`; both also give the bio | $0.000556 (fallbacks: at most $0.0006, $0.00188) |
| Bios | `litescrape /tiktok/profile`, for each account found and for the biggest handles with no other evidence, at most `BIOS` (30) a run. A slideshow post carries its creator's bio already, at no cost. Fallbacks: `crawl4ai /tiktok/profile`, then `anyapi /tiktok.profile` | $0.00015 each (fallbacks: $0.00025, at most $0.0003) |

So usually 1-2 cents a keyword, and at most about $0.074 when every search falls back
to apidojo and the Photo tab runs all 25 pages, plus under a cent for the accounts and
the bios. Say the figure before the run. The bill line is the real cost Monid reported
for each run.

**The fallback chains** (`scripts/monid.sh`). When an endpoint keeps failing (an error
page after its retries) or finds nothing, the next endpoint of its chain answers that
call, and the run says so in one line ("tikhub keeps failing; moving on to
scrapecreators for this search"). Every endpoint's answer is written in one row format
(`scripts/search_norm.py`), so `candidates.tsv` and the Atlas read them the same way; the
raw answers stay in `searches/.raw/`. A run that Monid made is always collected, never
paid twice: a run left going is collected on the next start, before any other endpoint.

The account search matches the handle and the display name, **not the bio** (tested
Dec 2026: a search for "catwise" returned the two accounts with the name in the handle,
not the eight with "Catwise" in the bio only). That is why the bios are read apart.

## Deciding, one handle at a time

`candidates.tsv` puts the evidence next to each handle:

| Column | Says |
|---|---|
| `names_app` | in how many of its posts the caption or a hashtag names the app |
| `in_handle` | the handle or the display name contains the app's name |
| `in_sound` | its posts use the app's own sound |
| `in_bio` | the bio names the app (`yes`, `no`, or `?` when not read) |
| `slideshows` | how many of its posts found are slideshows |
| `source` | `r1`, `r2`, `account`: which step found it |
| `profile`, `bio` | the profile link and the bio text |

Rows with evidence sort first. The handle, the display name and the bio are proof as
much as a caption: an account named `<app>.app`, or a bio that says "ambassador for
<app>", promotes the app.

The rule is **evidence in, no evidence out.** A false positive here is scraped at R3,
its posts enter the teardown read, and the teardown describes an account that has nothing to
do with the app. Nothing after this stage can undo that.

    scripts/state.py handle <project> <app> <handle> "bio: ambassador for the app; 3 of 5 captions name it"
    scripts/state.py reject <project> <handle> "keyword match only — sells a course"
    scripts/state.py handle-set <project> <app> <handle> own yes    # the app's own account

Write every decision down, rejections included. A rejected handle is never scraped and
is never re-examined. The account search returns look-alike names (`chatwise` for
`catwise`): with no bio and no post that names the app, reject them.

## The hidden promoters

The best posts often do not name the app at all. The app is on the screen for two
seconds, nothing in the caption, and the comments ask "what app is this". Those are the
posts most worth finding, and the caption columns cannot see them. Read the bio first:
it often names the app when the posts do not.

For a big post with no evidence in any column, read its comments:

    scripts/network.sh <project> <app> --comments "<best_url>" ["<url>" ...]

It prints the comments that name the app, ask for one, or were liked by the author —
the author's own reply naming the app is as good as a caption. Under half a cent a post.
The comment read is a fallback chain: scraptik first (40 comments with the replies), then
TikHub, ScrapeCreators and AnyAPI, each in the same comment shape.
Add the handle with the comment as the evidence, quoted.

## The user's check, before the harvest

The ledger is your judgement. Before any money goes to the harvest, the user looks at
each kept creator. Keep it simple: a short plain list in chat, no page.

1. When every app has its handles, print the list:

        scripts/state.py to-check <project>

2. Send it to the user as it is, one profile link a line with the app, and ask in one
   sentence: "Open each profile. Which ones are dedicated promoters of the app, and which
   should I reject?" Nothing else in that message.
3. Wait for the answer. Then record it (each confirmed creator shows "to harvest" in the
   flat view at once):

        scripts/state.py checked <project> <handle> [<handle> ...]     # confirmed
        scripts/state.py reject <project> <handle> "rejected by the user: <their words>"

   A handle the user did not mention stays unchecked: ask about it once more, in one line.

`harvest.sh` takes only the checked handles. An unchecked handle is skipped with a note,
however it is named, so the check cannot be skipped by accident.

## Finish, per app

Record what the network is, in one line, in `research/<project>/<app>/NETWORK.md`: the
handle count, the shape (a brand account, personas, rented creators), how many came from
R1, the rejected count, and how many the user confirmed. When every app in the ledger
has a network and the user's check is done:

    scripts/state.py set <project> network done

Report the ledger per app and the R3 bill for the checked handles only: handles × 20
posts × $0.00045, about one cent a creator (half that for a creator below the bar of 10k views or 100 likes, which
stops after its 10 popular posts). The harvest runs every checked creator in one run.
Get one yes on the number before running `harvest`.
