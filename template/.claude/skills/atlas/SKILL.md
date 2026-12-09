---
name: atlas
description: Starts the Organic Factory UI on http://localhost:3210 and walks the user through it by URL — the home base of each app, the studio, the post and handle pages, and the Atlas, its research part (an orb with one cluster per app, a page per app, account and post). Not a stage; run it whenever there is something new to look at.
---

# The Organic Factory UI (and the Atlas, its research part)

The whole interface is the **Organic Factory UI**. The **Atlas** is only its research
part: the orb, the app, account, post and thread pages, and the map. The folder is still
called `atlas/` and the command `ugckit atlas`.

    scripts/atlas.sh            # rebuilds the index, serves http://localhost:3210
    scripts/atlas.sh --index    # rebuild the index only
    scripts/atlas.sh --dev      # the development server, only to change the Atlas code
    scripts/atlas.sh --open "<path>"   # send the open Atlas to a page (§ The live Atlas)

`install.sh` installs the Node dependencies. If they are missing (Node came after the
install), the first run installs them and takes a minute or two; say so before you start it. It needs Node 22.18+; if `node` is missing, say how to install it and stop.

## When to run it

- **In setup, right after the install checks** (the `setup` skill, step 1): start the
  server in the background, and open no page. There is no blank canvas.
- **As soon as the app's name is known** (the `setup` skill, § 2): make its workspace
  (`state.py init <slug>`) and open `http://localhost:3210/app/<slug>/canvas`, its canvas
  (the eight phase cards), in the same turn. The user watches each phase fill in from there. It stays running.
- When the `harvest` starts: send it to `/posts?app=<project>`. Each creator lands as
  it is pulled, a creator below the bar with its 10 popular posts and the mark; start the
  Atlas again only if it is not running.
- After `harvest` and `teardown` — the videos, slides, notes and the thirteen
  headings appear.
- Whenever the user asks what the research found. The Atlas is the answer; a list in
  the chat is not.

Start it in the background and wait for the "serving" line. It keeps running and
re-indexes by itself on every write (§ The live Atlas); `--index` is only for when it is
not running. It serves a production
build: a change to the Atlas code (`atlas/app`, `components`, `lib`) shows only after a
restart, which builds again (about 20 seconds). While you change that code, run `--dev`.

## The live Atlas

While it runs, the Atlas follows the work. The user sees it beside the chat, so show the
work there as it happens.

- **New data shows by itself.** The server watches `research/`, `apps/` and the ledger.
  A write there re-indexes (a few seconds at most, however many files land), and the open
  page shows the new posts and creators with no reload. A script only has to write its
  files as it goes. You do not need `--index` while the Atlas runs.
- **You send the Atlas to the right page** when a piece of work starts, with one command:

        scripts/atlas.sh --open "/atlas?app=<project>#handles"

  Every open page goes to the path. Give a path on this server, in quotes. If the Atlas
  is not running, the command says so: start it, then give the link instead.
- **A short look:** `--open "<path>" --for <seconds>` goes to the path, then back to the
  page it showed before, by itself, unless another page was sent in between.

Which page, at which step:

| Step | Page |
|---|---|
| Setup, as soon as the app's name is known | `/app/<slug>/canvas` (the app's canvas: the eight phase cards) |
| R1 `apps`, the whole stage | `/app/<project>/canvas`, the canvas: the five slots in the phase 3 card, Competitor apps, searching while a round runs, each filling with an app's icon and name. The searches' posts are shown nowhere |
| R2 `network`, from the user's yes on the app list | `/atlas?app=<project>#handles` (the flat view: every creator found, for every app, from the free `--free` runs on; state found, kept, to harvest, rejected; a handle opens its TikTok profile) |
| R2 with the niche search beside it | the flat view stays; a niche update is chat only |
| The niche handoff, once: the first small niche search is done (`niche-search` § Finish) | `/app/<project>/niche?edit=1` (Edit marks on), with the request for sample marks and the scroll links; back to the flat view at the next promoter update after both are in |
| R3 `harvest`, while it runs | `/posts?app=<project>` (posts show in All Posts only from the harvest on); niche results that land are said in chat only |
| R4 `teardown`, before the read | `/posts?app=<project>&media=1` (only posts whose video or slides are on disk) |
| R4 `teardown`, at each app's writing | `/brand/<app>` |
| `niche-curate`, every cleanup | no change: the Atlas stays where it is; the ruled-out (`?marks=out`) and Study (`?marks=study`) views go in chat as links |

Send it once per step, not per file. Do not send it while the user is answering a
question on another page.

## How to show it

Every view is a URL. Give the user the link, in this order, one at a time, and say what
they are looking at in one sentence each:

1. `http://localhost:3210/orb` — the sphere. One cluster per app; plate size is views.
   Drag to spin, click a plate to open that creator.
2. `http://localhost:3210/brand/<app>` — the app's front door: every account in its
   network in one carousel, the network totals, the teardown's thirteen headings.
3. `http://localhost:3210/account/<handle>` — one creator: the full post table, the
   cover grid, the hooks of its posts read.
4. `http://localhost:3210/post/<id>` — one post: the video or the slides, the verbatim
   on-screen text, the tags and the evidence for each.
5. `http://localhost:3210/thread/hook/<id>` — the same hook across every app studied.
6. `http://localhost:3210/map` — every URL that currently resolves, on one page.

The slideshow path's pages, the rest of the Organic Factory UI, read `apps/<slug>/` live:

7. `http://localhost:3210/` — the apps; `/app/<slug>` — the home base of one app, for the
   daily work: the tracker of the eight phases, what waits for whom, the read;
   `/app/<slug>/canvas` — the canvas, the eight phases as cards, open during onboarding
   and R1.
8. `/app/<slug>/niche` — one explorer over the searched posts, the batches and the scroll,
   with the edit mode that marks a post Rule out or Study (`niche/marks.json`, the
   `niche-curate` skill), then the findings (phase 4).
9. `/app/<slug>/strategy` — the account set and the app fit (phases 5 and 7).
10. `/app/<slug>/handles`, `/app/<slug>/handle/<handle>` — the identities and their
    steps (phase 6); the ticks and approvals are made here.
11. `/production/<slug>` — the studio, the board of the plan; `/production/<slug>/<date>/<short>/<n>`
    — one post: the deck, the candidates, the approvals, the send, the read (phase 8).
    A `Kind: video` row of the plan is a video post on the same page: its idea fields; for a
    row with `Recreate`, the Reference stage first (the reading of the reference post:
    the clip at its range, the cuts, the contact sheets, the pace, the transcript, the
    watching report, the breakdown, the hook job and recipe or local candidate, and whether
    `reading.py check` passed; `reference-read` fills it); then
    `REVIEW.md` (Approve plan, or Send back), then the locked plan's beats and prompts beside
    the 9:16 frame, which plays `pipeline/character/<video>/final/<video>.mp4` once it is
    delivered (Approve for posting, then Send to TikTok drafts, Schedule direct post, or Mark
    as manually posted, as for a slideshow; no Export). No slide navigator. Between the lock
    and the delivered file, the production is under the frame: the storyboard and its
    computed cost (Approve storyboard, Send back: gate A), each segment's takes with the
    reference clip, the keyframe and the identity gate (Approve this take with its checks,
    Reject with what failed and "Generate it again": gate B; "Approve anyway" with a required
    note when a measured gate failed), each phone segment's
    composite (Approve composite) and the cut (Approve the cut, Send back: gate C). Each
    click is a line in the log; the agent records it with `review.py ... --from-atlas` and
    takes the next step. The sentence under the title says whose turn it is.

Say which page to open after each phase: the canvas after `product`, the niche page
once, at the handoff after the first small `niche-search` (`niche-search` § Finish), the strategy page after `account-architecture`
and `app-fit`, the handle page during `handles`, the studio after `plan`, the post page
during production. `scripts/atlas.sh --index` rebuilds every index (the research, the
niche, the production); the handle pages and the log are read live.

**Two platforms.** When an identity also posts on Instagram, the home base, the studio,
the handle page and the post page show both accounts, each with its icon, and a switch
(both platforms · TikTok · Instagram) that the figures follow. The post page shows each
leg's state (posted, failed, not on this post) and the control "Do not post on
Instagram". Instagram saves are shown as "not reported"; saves/view is TikTok's. Nothing
changes for an app on TikTok only.

The command bar at the top of every page takes an app name, an `@handle`, `hook: <name>`
or a post id. `/` focuses it.

## What it will not show

Only what is on disk. A post with no `notes.md` has no frame-read hook; a post with no cover has
no plate image and is drawn as text; an app with no `TEARDOWN.md` shows thirteen empty
headings. Say what is missing and which stage fills it — do not describe the Atlas as
complete when the index report says otherwise.

To put App Store facts on an app's page, write `research/<project>/<app>/app.json` with
`fullName`, `publisher` and an `appStore` object (`rating`, `ratingCount`, `revenue7d`,
`downloads7d`, `released`, `categories`, `source`, `checked`). Only with a source you can
name — the panel is evidence, not decoration.
