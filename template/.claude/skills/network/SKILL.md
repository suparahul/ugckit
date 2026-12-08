---
name: network
description: Stage R2 — for each app, find the handles that really promote it and reject the false positives. Starts from the creators R1 already found, then searches only to find more (posts of the last six months and the last month, slideshows, accounts named after the app, bios), at most about seven cents a keyword. Ends with the user's check of the kept creators in chat; only the creators the user confirms go to the harvest.
---

# Stage R2 — network

    scripts/network.sh <project> <app> ["<keyword>" ...]

Writes `research/<project>/<app>/candidates.tsv`: one row per handle with the evidence
columns. Run it once per app in the ledger, one app at a time.

## The Atlas: open the app's creator list first

When you start an app, send the open Atlas to its creator list:

    scripts/atlas.sh --open "/atlas?app=<project>&brand=<app>#handles"

Each creator the user confirms (`state.py checked`, § The user's check) appears there at
once, marked "to harvest"; the harvest then fills its figures. The posts this stage's
searches find land on All Posts (`/posts?app=<project>&tab=unheld`) as they come.

## Start from R1

The R1 searches already saved the posts and the creators that name each app. The script
reads them first, for free: every post in `research/<project>/searches/` whose caption,
hashtags, handle, display name, sound or bio names the app goes into `candidates.tsv`
with the source `r1`. Read those rows first. The searches below only find more.

No creator and no search is paid for twice:

- a keyword R1 already searched is copied from R1, not searched again;
- a bio read once is kept in `research/<project>/searches/profiles/` for every app;
- a creator already harvested under another app is copied by `harvest`, not scraped again.

With no keyword, the script runs only the free R1 step, the account search on the app's
name and the bios. That is often enough for a small app: start there, and add keywords
when the network looks thin.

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
| Posts, the last six months and the last month (no all-time search) | `apify /apidojo/tiktok-scraper`, `dateRange` `LAST_SIX_MONTHS` and `THIS_MONTH`, 40 results each | $0.036 a keyword |
| Slideshows, beside the posts | `tikhub /api/v1/tiktok/web/fetch_search_photo`, the Photo tab, paged on to 25 pages of 20 (500 posts) or until the tab has no more (`PHOTO_PAGES` changes the depth); R1's pages of the same keyword are copied free. No date filter on the server: posts older than six months are dropped when read. `PHOTO=0` skips it | $0.0015 a page, at most $0.0375 a keyword |
| Accounts named after the app, once per run | `everyinfra /tiktok/user_search` on the first keyword (`ACCOUNT_QUERY` to change it), up to 20 accounts | $0.000556 |
| Bios | `litescrape /tiktok/profile`, for each account found and for the biggest handles with no other evidence, at most `BIOS` (30) a run. A slideshow post carries its creator's bio already, at no cost | $0.00015 each |

So at most about $0.074 a keyword (less when the Photo tab ends early, as it often
does), plus under a cent for the accounts and the bios. Say the
figure before the run.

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
its hooks enter the hook bank, and the teardown describes an account that has nothing to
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
Add the handle with the comment as the evidence, quoted.

## The user's check, before the harvest

The ledger is your judgement. Before any money goes to the harvest, the user looks at
each kept creator. Keep it simple: a short plain list in chat, no page.

1. When every app has its handles, print the list:

        scripts/state.py to-check <project>

2. Send it to the user as it is, one profile link a line with the app, and ask in one
   sentence: "Open each profile. Which ones are dedicated promoters of the app, and which
   should I reject?" Nothing else in that message.
3. Wait for the answer. Then record it:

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

Report the ledger per app and the R3 bill for the checked handles only: handles × 50
posts × $0.00045, about two cents an account, split as the `harvest` skill runs it —
pass 1 (the top three handles of each app; the first app comparison in the Atlas comes
after it) and pass 2 (the rest). Get one yes on the number before running `harvest`.
