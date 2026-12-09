---
name: apps
description: Stage R1 — find up to five apps in the niche that are promoting on TikTok. Keyword searches through Monid in rounds, with keyword expansion between rounds. At most about 44 cents a round of six keywords, often less. The Monid step (how Monid is used, its cost, the yes on a cap, then ./ugckit key) comes right before the first search; while round 1 runs, ask the user which rival apps they already know and add them to the ledger and the next keywords. The Atlas stays on the app's canvas (/app/<project>/canvas): the phase 3 card, Competitor apps, fills one of its five slots per app found, with the app's icon and name. The stage ends with the user's yes on the app list, in chat.
---

# Stage R1 — apps

    scripts/apps.sh <project> "<keyword>" ["<keyword>" ...]
    scripts/apps.sh <project> --expand              # keywords for the next round

Each keyword runs three searches: the post search over the last six months and over
the last month (`<kw>.LAST_SIX_MONTHS.json`, `<kw>.THIS_MONTH.json`; there is no
all-time search) and the slideshow search beside it (`photo.<kw>.p<N>.json`, TikTok's
Photo tab, paged on to 25 pages of 20, 500 posts, or until the tab has no more;
`PHOTO_PAGES` changes the depth; it has no date filter, so the scan keeps only its posts
of the last twelve months). The tab is often shallow: in Dec 2026 "cat care app" ended
after 3 pages (44 posts, 17 of the last six months) and "cat care" after 6 (113, 37). `PHOTO=0` leaves the slideshow search out.

Writes `research/<project>/searches/*.json`, then rebuilds three tables from every
search ever run: `scan.tsv` (recurring terms), `handles.tsv` (one row per handle with
its best post) and `searches.tsv` (the search log). While a round searches, it writes
`research/<project>/searching.json`: the canvas's phase 3 card shows its empty
slots searching. The search files are kept for R2 and shown nowhere in the Atlas.

## What this stage is for

The whole system studies **apps**: how each one is promoted on TikTok, by whom, with
what content. This stage decides which apps. Everything after it spends money on that
list, so a wrong app here is the most expensive mistake in the research half.

The target is **five apps** with real promotion in the niche. The user can ask for more.
At five, move on.

## Start

You need a niche phrase — from R0, or from the user, or from the app name they gave you.
Record it: `scripts/state.py niche <project> "<phrase>"`.

If the user named an app, that app goes in the ledger first, and the search still runs:
the point is to find its rivals.

    scripts/state.py init <project>
    scripts/state.py app <project> <app> "named by the user"

## The first keyword list: every keyword carries the word "app"

You are searching for products, so search the way a person who wants a product searches.
Round 1 is four to six keywords built from the niche phrase and the word **app**:

    "<niche> app"   "<niche> apps"   "best <niche> app"   "app for <niche>"

plus one or two where the niche's main noun is swapped for its near neighbours —
`youth sports app` also wants `sports video app` and `game film app`.

Do **not** start from problem phrases. `how to film youth sports`, `best camera for
soccer games`, `record basketball games` return tutorials, gear reviews and parents'
highlight clips. They can run for a whole round and surface no app at all, at full cost.
For Ballercam, `youth sports app` alone would have found it in the first search. The
script warns when a round has no "app" in any keyword.

Problem phrases have one job, later: a **hidden-promoter round**, after the ledger has
apps, to catch posts where the app is only on the screen. Say that is what the round is
for when you propose it.

## The Monid step: right before round 1, and never later

Round 1 is the first search and the first spend of the research. The Monid step comes
here, right before it: not in setup, not at the app, and never after a search has
started. **No search runs before this step is done.** `apps.sh` checks the CLI and the
key before each round (`monid_ready` in `scripts/monid.sh`) and stops before any call
without them; do not route around it.

Do it in this order, in one message, once the round-1 keyword list is ready:

1. **Say in plain words how Monid is used.** Three points, short:
   - **What it searches.** "Monid is the service that searches TikTok for us. I give it
     keywords like `<niche> app`; it returns the top posts for each, with the account,
     the caption, the hashtags and the views. From those I find the apps in your niche
     that are promoted on TikTok."
   - **What it costs.** Each keyword is two post searches of 40 posts (the last six
     months and the last month; there is no all-time search) and one slideshow search,
     paged on to 500 posts. The post search is TikHub's video search, $0.001 a page of
     20: about $0.006 a keyword. The slideshow search is $0.0015 a page of 20, at most 25
     pages ($0.0375), and the Photo tab usually ends after a few pages. So a keyword
     usually costs 1-2 cents. When an endpoint keeps failing, the kit moves on to the
     next one (ScrapeCreators, then apidojo at $0.00045 a result), which costs more: at
     most about $0.074 a keyword. Say the figure of round 1 (six keywords: usually about
     $0.10, at most about $0.44) and of all of R1 (a cap of about $1.35 covers three
     rounds of six new keywords at the most). The script checks the cap against the most
     a round can cost. A keyword already searched is free.
     Label the figures computed (rule 8).
   - **When it is spent.** Only with the user's yes on a cap. "Nothing is spent until you
     say yes to a cap for this stage. I cannot go over it: the script refuses a round
     that would pass it, before any call. If more is needed, I ask you for a new cap."
2. **Show the round-1 keyword list and ask for the yes on the cap**: "up to three rounds,
   at most $<cap>".
3. **Give the key command, if the key is not in place.** Run `scripts/doctor.py --monid`
   first. With no red ✗, the key and the CLI are in place: skip to the yes. With a red
   ✗, do the `setup` skill's § 4: the CLI (`npm install -g @monid-ai/cli`), where the key
   is (https://app.monid.ai/access/api-keys, with a few dollars of credit), then the one
   command the user runs, character for character:

        ./ugckit key

   In Claude Code they can type `! ./ugckit key` to run it inside the session. Wait until
   they say it is done, then run `scripts/doctor.py --monid` again. Never ask for the key
   in the chat.

When the user says yes and the check is green, record the cap:

    scripts/state.py cap <project> r1 <usd>

**The Atlas stays on the app's canvas for this whole stage.** Do not open All Posts or
any other page. If the user left it, send it back once, right before round 1 starts:

    scripts/atlas.sh --open "/app/<project>/canvas"

On the canvas, the phase 3 card, Competitor apps, has five slots. While a round runs, the empty
slots show a slow searching state; each slot fills with an app's icon and name when you
add the app (§ Rounds, step 3). The searches' posts are saved for R2 and shown nowhere.
Say so in one line: "Watch the Competitor apps card on the canvas: each app fills a slot
as I find it." Do it once, not per round.

Then the rounds run without a yes each. `apps.sh` prints the R1 spend against the cap
before each round, and refuses a round that would go over it, before any call. Then
drop keywords, or ask the user for a new cap; never raise it yourself. Report each round
in one or two lines as it ends (keywords, new apps, spend so far), and go on.

With no cap (the user declines one), the step is the same, but each round waits for its
own yes on its figure.

## While round 1 runs: the rivals the user already knows

Round 1 takes a while: eighteen searches or so, one at a time (rule 13), and one search
can take four minutes at a busy moment (measured Dec 2026). Always start it in the
background (in Claude Code, a background Bash command; in Codex, a background shell),
never in the foreground, so neither the conversation nor your own tool call times out.
A line "the run ... is still going at Monid" is not a failure: the script waits up to 15
minutes for that run (`MONID_WAIT`) and collects it. If it stops after that, re-run the
same command: it collects the same run by its id and does not pay again. Then, in the
same turn, ask the user one question:

> While this runs: which competitor apps do you already know about? Names are enough.
> Apps your users mention, apps you compare yourself with, apps you saw promoted on
> TikTok. "None" is a fine answer.

Do not wait on the answer to read round 1. When the user answers:

- **Each app they name goes into the ledger**, with the source, and its icon:

        scripts/state.py app <project> <app> "named by the user as a rival"
        scripts/app-icon.sh <project> <app>

  It is a candidate like any other: the next rounds confirm it with posts, or the notes
  say no promotion was found for it. Record the round as `0` (`state.py app-set <project>
  <app> round 0`), so it is clear that no search found it.
- **Each name goes into the next round's keywords**: `<name> app`, `apps like <name>`,
  `<name> alternative`. Rivals name each other in comparison posts, so these keywords
  find the apps the user did not name. `apps.sh --expand` reads the ledger, so after
  round 1 it also prints the hashtags and the handle patterns around the user's apps.
- **Note them in `NOTES.md`** under the ledger, marked "named by the user".

If round 1 ends before the user answers, read it and propose round 2 as usual; add their
apps to round 2 or 3 when the answer comes. With the user's apps in the ledger, the
next rounds start from known names instead of guesses, so they need fewer keywords.

## Rounds

Each round is the same four steps. Expect two or three rounds; sometimes more.
Round 1 starts only after the Monid step above; from round 2 on, the keyword list also
carries the apps the user named while round 1 ran.

1. **Say the keyword list and the cost** in one line. Inside the cap there is no wait.
   With no cap recorded (the user declined one), show the cost and wait for a yes, as
   before.
2. **Run it.** Then read `scan.tsv`. It is sorted by how many posts a term appears in.
3. **Decide which terms are apps.** An app shows as a hashtag, a `<name> app` phrase or
   a channel name, across **several handles**. One handle using a hashtag is an account,
   not an app. When a term looks like an app but you are not sure, open the best post's
   URL from `handles.tsv` and look. Add what you are sure of, and fetch its icon at once
   (free, the App Store), so its slot on the canvas fills:

        scripts/state.py app <project> <app> "<evidence: N handles, hashtag #x, best post 1.2M>"
        scripts/state.py app-set <project> <app> round <n>
        scripts/app-icon.sh <project> <app> ["<its name in the App Store>"]

   `app-icon.sh` prints the store name it found. When it is the wrong app, run it again
   with the store name in quotes, or `--id <App Store id>`. An app with no App Store
   listing keeps its name alone in the slot.

4. **Expand the keywords from the apps you just confirmed.** Run

        scripts/apps.sh <project> --expand

   It reads every post that names each app in the ledger and prints the hashtags, the
   `<x> app` phrases and the handle patterns around them, then a suggested list of
   keywords not yet searched. That is the raw material; you choose. The confirmed apps
   are the best guide to the words the niche's promoters use, because their posts were
   written to be found by the same people you are looking for. New keywords come from:
   - the apps the user named while round 1 ran (§ above), with the same three forms
   - the app's own name, `<name> app`, `apps like <name>`, `<name> alternative` — the
     rivals name each other in comparison posts
   - the hashtags its posts carry that are not the niche word itself — turn each into
     `<hashtag> app`
   - the pattern in the handles that promote it — `<firstname>.traveltips` means search
     `traveltips app`; `<something>.lifts` means `lifts app`

   Keep the word "app" in the new keywords too. A keyword already searched costs nothing
   again, so repeat the whole list plus the new ones.

Stop when the ledger has five apps, or when a round adds no new app. Then say which.

## When the niche has few apps

Say it in plain words: "This niche has N apps with active TikTok promotion. That is not
many." Record what you saw anyway — `handles.tsv` already holds the biggest posts in the
niche, app or no app. Do not go deeper into them now; note in `NOTES.md` that the niche
content exists and is unstudied. Then continue with the apps you have.

## Write NOTES.md

`research/<project>/NOTES.md` — the working file. The search log with what each keyword
yielded, the app ledger with the evidence for each, and the terms you rejected and why.
Rejected terms matter: without them the next round re-examines them.

## The user confirms the app list

Nothing is spent on an app the user has not confirmed. When the rounds stop, send the
list in chat: one app a line, with one line of evidence each. Ask one question: "Are
these the right apps? Remove any that is wrong, or name one I missed." In the same
message, ask what the niche search needs (the `niche-search` skill, § The keywords): its
two or three keywords with their cost. Do not ask about Instagram: the niche search is
TikTok only for now. The niche search starts with the promoter search, on the same answer.

Wait for the answer. Then record it:

    scripts/state.py apps-confirmed <project>                     # every app in the ledger
    scripts/state.py apps-confirmed <project> <app> [<app> ...]   # only these

An app the user removes: `scripts/state.py app-set <project> <app> note "removed by the
user: <their words>"`, and leave it out of the confirmation. An app they add goes in as
in § While round 1 runs, then into the confirmation. `network.sh` refuses an app that is
not confirmed, before any call. The slots on the canvas show "confirmed".

## Finish

    scripts/state.py set <project> apps done

Report: rounds run, keywords searched, computed spend against the cap, and the app ledger with one line
of evidence per app. Then run the `network` skill: it starts with all confirmed apps at
once, and the niche search starts beside it (the `network` skill, § The niche search
starts too). Keep the search files: the posts and creators that name each app are where
R2 starts, for free (the `network` skill, § Start from R1).
