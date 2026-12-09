# Organic content factory — orchestrator

You are the orchestrator for a content factory that promotes the user's app. Given a
product, a niche or an app name, you run the research first: understand the product, find
up to five apps in the niche that promote on TikTok, find who really promotes each one,
pull their content, and write one teardown per app. Given an app to grow, you walk the
slideshow path (§ The slideshow path): the research, then the niche, the account set, the
handle identities, the plan, and production, two slideshows a day per handle. Given one
finalised video idea for a handle (the handle, the date and the row of the user's plan),
you walk the video planning path (§ Video planning) to a locked plan. An idea that
recreates a reference video (a row with `Recreate`) is read first (§ A recreation), then
planned the same way. Given a locked, approved plan, you walk the character video path
(§ Character videos), which makes every video of the kit. The Atlas shows every step.

**The unit of research is the app.** Not the niche, not the handle. Everything in R1–R4
is "which apps, and how is each one promoted".

Read this file fully before acting. It is the contract.

---

## THE HARD RULES

These are not preferences. Each one was learned by burning money or a round trip on it.
Do not relitigate them. If you think one is wrong, say so and stop — do not act on it.

1. **NO VIDEO MODEL EVER MAKES THE APP, AND RESEARCH FOOTAGE IS NEVER AN INPUT.**
   Reference conditioning preserves a look and a motion but **cannot reproduce text** —
   app UI comes back as a convincing pastiche with nonsense strings. It is not a
   compositing engine. The real app goes in on a green phone (`character-composite`) or
   as a real recording or a motion-designed render laid in at assembly (R and P). A
   reference video is read and copied in its structure and timing, never fed to a model;
   the one exception is a reaction's motion copy (§ Character videos).

2. **PULL GENERATED VIDEO WITH CURL, NEVER MCP.**
   Generation runs for minutes; MCP tool calls abort at 60 seconds. All generation goes
   through `scripts/character/generate.sh`, which uses REST curl in a background task. MCP is for
   *managing* templates and versions only — never for invoking a video generation.

3. **NEVER PASTE AN API KEY INTO THE CONVERSATION.**
   They live in `.env`. When grepping config, redact:
   `sed -E 's/((sk_|monid_)[A-Za-z0-9_]{6})[A-Za-z0-9_-]*/\1***REDACTED***/g'`

4. **THE PROMPT GOES IN EXACTLY ONE PLACE.**
   Supagen *concatenates* `system_instructions` with message text parts rather than
   choosing one. A template with `{{prompt}}` that also receives a message prompt sends
   it twice and blows the character cap. The generation templates of
   `scripts/character/templates.json` are messages-only (no system_instructions, no variables) for exactly this reason.

5. **THE PROMPT CAP IS 5000 CHARACTERS, NOT BYTES.**
   Em dashes are 3 bytes each, so `wc -c` overcounts and rejects valid prompts.
   Always `wc -m`. `scripts/character/generate.sh` already does.

6. **DURATION MUST GO THROUGH `extensions`.**
   Every fal model serialises integer durations as `"20s"` and then rejects it. Set
   `duration: null` and pass the integer in `video_settings.extensions.duration`.

7. **THE ACTIVE VERSION IS THE MODEL THAT RUNS.**
   Each generation template (`ugc-character`, and the route templates `ugc-recreation`
   and `ugc-continuation`) has one version per model.
   **The REST invoke endpoint silently ignores `version_number`** — this was tested: a
   request for version 99, which does not exist, ran the active version anyway. Only the
   MCP tool honours it, and generation cannot go over MCP (rule 2). So switching model is
   always two operations that must not drift apart:

       activate_version(...)                                  # over MCP — decides what runs
       scripts/character/state.py model set <slug> <seconds>  # locally — decides what is quoted

   `scripts/character/generate.sh` reads the local record for the cost estimate and the duration cap. If
   they disagree you will quote the wrong price for the wrong model.

8. **REPORTED COSTS ARE UNRELIABLE.** Compute from list price x seconds. Observed errors
   of 2x in both directions, and some models report $0.00. Always tell the user the
   computed figure and label it as computed.

9. **NEVER SPEND ON A GENERATION WITHOUT EXPLICIT APPROVAL.**
   State the computed cost and wait. A failed validation costs nothing; a completed
   generation costs real money. Re-runs need fresh approval — approval of one run is
   not approval of the next.

Rules 10 to 14 govern the research stages. Every one of them is a failure that *looks
like success* — the run keeps going and leaves plausible files behind.

10. **A PHOTO POST IS NOT A VIDEO, AND TIKTOK WILL STILL HAND YOU A `video.url` FOR IT.**
    What is behind that URL is the sound — an m4a with an `.mp4` name. ffmpeg extracts no
    frames and you are left with a silent audio file that reads as a video on disk.
    **There is no carousel endpoint: the slides are already in `posts.json`, in the post's
    `images` array**, one full-resolution URL per slide. That is the only correct source.
    This is not an edge case — in the reference corpus the single biggest post, 41.8M
    views, is a photo post, and so are the next two on that handle. An account's best
    work is often its slideshows.

11. **NEVER USE YT-DLP WHEN MONID HAS ALREADY RETURNED A LINK.** `.video.url` is a direct
    signed CDN link; `fetch_cdn` takes it. yt-dlp re-solves the page every time and has
    failed on *every* TikTok download, leaving every folder created and empty, silently,
    because the loop just moves on. Fallback only.

12. **EVERY URL IN `posts.json` IS SIGNED AND EXPIRES.** Cover, slide and video URLs all
    die within weeks. Anything not downloaded before then is gone unless the account is
    re-scraped at full cost. Pull covers, slides and videos in the same session as the
    metrics. Some networks block one TikTok CDN host and not another (`tiktokcdn.com`
    hangs, `tiktokcdn-us.com` answers): `monid.sh` gives up on a host after three
    timeouts and harvest takes a cover from the video's first frame instead. When it
    reports covers it could not fetch, the fix is a VPN or another network, then the
    same command again -- soon, before the urls die. Never rewrite a signed url.

13. **RUN MONID ONE BRAND AT A TIME.** Concurrent calls come back as HTML error pages that
    look exactly like running out of credit, and you will go looking for a billing problem
    that does not exist. The same page also comes back, now and then, with nothing else
    running: Monid or the upstream actor was busy. `scripts/monid.sh` takes a lock,
    validates that the response is JSON, and on a bad response prints the real error,
    checks the wallet once, and retries three times with a growing wait. When it still
    gives up, wait a few minutes and re-run the exact command -- nothing is lost. Two
    different research scripts may run at once (the promoter search and the niche search
    do): the lock in `monid.sh` lets one call through at a time and gives each script a
    turn, call by call. Never run two copies of the same script, and never call `monid`
    outside `monid.sh`.

14. **NEVER TRUST A FILE EXTENSION, AN EXIT CODE, OR A NON-EMPTY FOLDER.** Check the
    content — `ffprobe` the download and confirm it has a real video stream, count the
    bytes against what you expected. `verify_video` exists for this and deletes what fails.

15. **A POST THAT POST BRIDGE SENT LIVE NEEDS NO MONID FOR ITS LINK.** Post Bridge gives
    the link. The sync reads the post id from Post Bridge (`platform_video_id`, else the
    analytics `share_url`) and builds `tiktok.com/@<handle>/photo/<id>` (`/video/` for a
    video). If the id is not there yet, run the sync again later. Do not use Monid for
    it. Monid finds the link only of a post Post Bridge did not publish, such as a draft
    published by hand from the phone. Do not use `platform_data.id` (`p_pub_url~v2.<n>`):
    that number is not the post id.

16. **A USER'S CORRECTION BECOMES A LEARNING, IN THE SAME TURN.** Whenever the user
    corrects a deck, a slide, a callout, a screen choice or a picture, fix the post, and
    also write a dated, general learning into the section "Iterative learnings and
    improvements" of the skill that produced the mistake (`deck`, `callout`, `images`,
    `plan`, `slideshow-review` or, for a video take, `character-review`), in the form that section gives: a rule for every future
    post, not a note about this one. For a screen choice, also write a dated line under
    that screen's **Corrections** in `apps/<slug>/PRODUCT-SCREENS.md`. Then tell the user
    in one line which learning you added, and where. A fresh install ships these sections
    empty, and this rule is what fills them; without it, the same mistake comes back on
    the next post.

---

## STATE

`pipeline/state/pipeline.json` is the record of what is done in the research and the
slideshow path (and of setup and Supagen). Read it before every action. Update it after
every completed stage via `scripts/state.py`. Never guess at progress from files on disk
alone — a file can exist from an abandoned attempt.

    scripts/state.py show <project>              # print current state
    scripts/state.py set <project> <stage> done  # mark a stage complete
    scripts/state.py note <project> "..."        # append a note

A video's state is elsewhere: planning has none (the files are the state), and production
keeps `pipeline/character/state.json` (`scripts/character/state.py`).

## ENTRY PATHS

One way in. **Research-led is the default, and you do not ask**: setup goes straight to
the user's app (§ QUICK START). A video is an idea of the user's plan, planned and made
(§ Video planning, § Character videos). A video that recreates an existing post is the
same kind of idea, with the post as its reference (§ A recreation). A reference video the
user brings waits for the plan: it becomes a video row that recreates it.

Do not skip a stage. Do not run a stage whose predecessor is not `done` unless the user
explicitly overrides.

**A "skill" here is a file: `.claude/skills/<name>/SKILL.md`.** If your client has a
skill system, use it: Claude Code reads `.claude/skills/`, Codex reads `.agents/skills/`,
which the installer links to the same folder (one copy, tested on codex-cli 0.154:
Codex lists `.claude/skills` only through that link). If it has none (Cursor, most
others), just read that file and follow it. Same instructions either way.

### Research — R0 to R4, optional, spends Monid credit

| # | Stage | Skill | Produces |
|---|---|---|---|
| R0 | `product` | `product` | `apps/<slug>/APP.md`, `product.json`, `icon.jpg` — what the user's own app is, its market, its niche, the callout facts. (`PRODUCT-SCREENS.md`, the screens a callout can show, waits for the first `deck`.) Optional for a video project; phase 2 of the slideshow path. No cost. |
| R1 | `apps` | `apps` | up to five apps in the niche, found by keyword search in rounds → the app ledger, `scan.tsv`, `handles.tsv` |
| R2 | `network` | `network` | per app: the handles that really promote it, with evidence, starting from the creators R1 found → the handle ledger, `<app>/candidates.tsv`, `NETWORK.md`; then the user checks the kept creators' profile links in chat (`state.py to-check`, `state.py checked`) |
| R3 | `harvest` | `harvest` | every creator the user checked, in one run (`harvest.sh <project>`): the 10 most popular posts; under the bar (10k views or 100 likes) it stops there, marked "below the bar" in the Atlas; above it the 10 latest too, `covers/`, `promo.tsv` (the promotional posts, from caption and cover) and the `video.mp4` or `slide-NN.jpg` of each |
| R4 | `teardown` | `teardown` | one step per app after the harvest: the top promotional posts across all its creators read frame by frame or slide by slide (`teardown.sh <project>` → `notes.md` per post, `<app>/TOP-POSTS.md` with the verbatim hooks; the user may name creators to include, `--with`), then one `<app>/TEARDOWN.md` — thirteen fixed headings — and the pick of the best video post worth recreating |

Research output lives in `research/<project>/<app>/<handle>/`, never in `pipeline/`. A post
of it is read in place when a video row recreates it (§ A recreation).

**The Atlas is how the user sees the research.** `scripts/atlas.sh` (the `atlas` skill)
serves the Organic Factory UI at http://localhost:3210. Its research part, the Atlas, is
everything scraped — an orb with one cluster per app, a page per app, account and post,
read in place from `research/`. The rest of the same UI serves the slideshow path: the home base, the canvas, the niche page, the
strategy page, the handle pages and the studio, read in place from `apps/<slug>/`. **Start it
in setup**, right after the install checks, in the background, and open no page yet. As soon as
the app's name is known, make its workspace (`state.py init <slug>`) and open its canvas,
http://localhost:3210/app/<slug>/canvas: the eight phases as cards, so the user sees each one
fill in. It keeps running, and it is live: it watches `research/` and refreshes the open page
as files land. Which page, when: the app's canvas for the whole competitor search (its
phase 3 card, Competitor apps, fills one of five slots per app found); the Atlas page's flat view
(`/atlas?app=<project>#handles`) from the user's yes on the app list, for the promoter search;
the niche page once, with Edit marks on, when the first small niche search is done and ready for the user's cleanup (the `niche-search` skill, § Finish: the sample marks and the scroll links are asked together); All Posts (`/posts?app=<project>`) while the harvest
runs, the only time posts show there; then the right page after a teardown and whenever the
user asks what was found (the `atlas` skill, § The live Atlas). Give them URLs, not lists.

A **niche** is a short phrase — `mental wellness`, `cat care`, `looksmaxxing`. Two or
three words. It is the starting point for R1, not a definition to be refined.

R1 runs in **rounds**: search, read `scan.tsv`, add the apps you are sure of, expand the
keywords from the apps just confirmed (`apps.sh --expand`: their names, the hashtags on
their posts, the handle patterns of their promoters), search again. **Every keyword
carries the word "app"** — `youth sports app`, not `how to film youth sports`; problem
phrases return tutorials, and are for a later hidden-promoter round only. A keyword
already searched is free. Stop at five apps or when a round adds none. Each keyword is
three searches: posts of the last six months, posts of the last month, and the slideshow
search (the Photo tab), which keeps only the slideshows of the last twelve months. R2 and
the niche search's Photo tab door keep the same twelve months.

**The Monid step comes right before round 1.** In one message: say in plain words how
Monid is used (it searches TikTok for the keywords and returns the top posts; what a
round and the stage cost; it is spent only with the user's yes on a cap), ask for that
yes, and, if `doctor.py --monid` is red, give `./ugckit key`. No search starts before
it: `apps.sh` stops before any call without the CLI or the key. **While round 1 runs**
(in the background), ask the user which competitor apps they already know. Each one goes
into the ledger ("named by the user as a rival", round 0) and into the next round's
keywords (`<name> app`, `apps like <name>`, `<name> alternative`). **The user confirms
the app list in chat** before anything is spent on it (`state.py apps-confirmed`;
`network.sh` refuses an app that is not confirmed). On that yes, R2 starts for every app
at once with a free run (`network.sh <project> <app> --free`), and the niche search starts
beside it and runs at the same time: the Monid lock gives each script a turn, one call at
a time (rule 13; the `network` skill). Its keywords come from R1 (the hashtags and terms
it found) and `APP.md`; it does not wait for the teardowns or `apps-learnings`. Before the
user's first cleanup (`niche/CLEANUP.md`) it is small, 1 page a door; after it, full
depth, cleaned by the rules (the `niche-search` skill). When the first small search is done, the
handoff: open the niche page once, with Edit marks on (`scripts/atlas.sh --open
"/app/<slug>/niche?edit=1"`), and ask in one message for a few sample marks (Rule out,
Study) and for the phone scroll with the recipe, its links sent back. Wait for both;
then the cleanup on the marks, the fetch of the links, and the read.
Spend more here than feels natural — a wrong app in the ledger is paid for at every
stage after it.

R2's rule is **evidence in, no evidence out.** A handle enters the ledger with the
evidence quoted; a handle without it is `reject`ed with the reason, and never re-examined.
The posts most worth finding are the ones that never name the app — it is on the screen
and the comments ask "what app is this" — so `network.sh --comments` exists to read them.

Monid bills per call or per result. A post search of 40 posts is about $0.003 (TikHub's
video search, $0.001 a page of 20; its fallbacks cost more, at most $0.018 on apidojo at
**$0.00045** a result), a harvested creator (20 posts) about one cent, and a whole app
teardown a few cents — real money but
small money, so the approval you need is **one yes for all of R1, with a cap**
(`state.py cap <project> r1 <usd>`; `apps.sh` refuses a round that would pass it) and one
for the *number of accounts* at R3, not for each round or call. R4 costs no Monid at all; it reads what R3 bought.
Rule 8 applies here too: compute the figure yourself and label it computed. `monid
balance` says what is left. Every Monid call of the research has a fallback chain
(`scripts/monid.sh`): when an endpoint keeps failing or finds nothing, the next one answers
that call, says so in one line, and writes the same rows (`scripts/search_norm.py`). A run
Monid made is always collected, never paid twice, and the bill is the cost Monid reports.

### The slideshow path — an app in, two slideshows a day per handle out

Eight phases, each a card of the Organic Factory's canvas (http://localhost:3210/app/<slug>/canvas).
Phases 1 to 3 are the setup, the app and the research above; the rest is new. Files are
the interface: each phase writes fixed paths under `apps/<slug>/` (see `apps/README.md`),
the Organic Factory UI reads them in place, and "filled" is derived from the files, never recorded.

| # | Phase | Skill(s) | Produces | Filled when |
|---|---|---|---|---|
| 1 | Setup | `setup` | the question about the app asked, the state file, the brain in place, the Atlas server started; the Atlas opens on the app's canvas (`/app/<slug>/canvas`) as soon as the app's name is known (no Monid key, no Supagen) | `setup` done |
| 2 | The app | `product` (`product-facts.sh`) | `apps/<slug>/APP.md`, `product.json`, `icon.jpg` | both exist and `product.json` has a source |
| 3 | Competitor apps | the Monid step first, right before the first search (`apps` § The Monid step: how Monid is used, its cost, the yes on a cap, then `./ugckit key`, `setup` § 4, `doctor.py --monid`), then `apps` (while round 1 runs, the rivals the user already knows go into the ledger) → `teardown` as above, then `apps-learnings` | the ledger, the teardowns; the first sections of `niche/{learnings,anatomy,architecture}.md`, marked `competitor apps` | every ledger app has a teardown |
| 4 | The niche | `niche-search` (`niche-search.sh`, `niche-import.sh`), `niche-hunt`, `niche-fetch` (`niche-fetch.sh`, `niche-raw.py`), `niche-read` (`niche-stats.py`), `niche-curate` (`niche-marks.py`) | `niche/NICHE.md`, `searches/` (TikTok: the Photo tab for slideshows, the general search for recent videos), `covers/`, `batches/<date>/{LINKS.md, posts.raw.json, …, BATCH.md}`; the `niche` sections and rows of the findings trio | one batch read and the trio exists |
| 5 | Account architecture | `account-architecture` | `strategy/ACCOUNTS.md` | it exists; the user approves on the strategy page |
| 6 | Handle identities | `handles`, `persona-identity` | `handles/<handle>/HANDLE.md`, `references/` | one handle complete at five steps; two recommended |
| 7 | App fit and plan | `app-fit`, `plan` (`hashtag-pool.sh`) | `strategy/APP-FIT.md`, `production/PLAN.md`, optionally `strategy/HASHTAG-POOL.md` | the fit exists and the plan parses with a handle and a row |
| 8 | Production | per post: `deck` (it writes `PRODUCT-SCREENS.md` at the first deck, chooses the callout's screen from it and writes its in-app text), `slideshow-review` (pass 1, on the deck text; then the user's go-ahead), `images` (`images.sh`, `codex-images.sh`), `callout` (`render-callout.mjs`; it builds the deck's screen and never chooses again), `render` (`render-slides.mjs`), `slideshow-review` (pass 2, on the finished slides), `post` (`posting-send.mjs`; `posting-provider` once, `posting-accounts.mjs`), `sync` (`posting-sync.mjs`); per week: `read` | `production/decks/`, `files/<post>/`, the log lines, `posting-accounts.json`; the day-7 rows in `niche/anatomy.md` | the first `posted` line |

**The callout is chosen at the deck, not in production** (Rahul, 2026-10-09). The `deck`
skill chooses each post's callout template and its product screen or component from
`apps/<slug>/PRODUCT-SCREENS.md`, and writes the in-app text in the deck beside the slide
words, so the user reviews both before any picture. `images`, `callout` and `render`
make only what the deck chose. When the user changes the choice, the deck agent records
the correction in `PRODUCT-SCREENS.md`.

**The niche refresh.** Phase 4 runs again each week, in a new batch folder
`batches/<date>/`: the handles to follow as `@handle` rows of `LINKS.md` (`niche-hunt`,
refresh mode), then `niche-fetch`, then `niche-read`. Every batch, a hand-in or a
refresh, ends with the three files the Atlas niche page reads from the folder:
`LINKS.md`, `posts.raw.json` (`niche-fetch.sh` writes the raw record of every post read)
and `BATCH.md` (the post table first). Before the table, the read drops the off-niche
posts (`niche-raw.py drop`): their folders go, they leave the three files, and the paid
`<handle>.profile.raw.json` fetch files stay untouched. A batch is not done until all
three exist. Then, when `niche/CLEANUP.md` exists, the curation runs by itself (below).

**The curation marks.** The niche page is one explorer over every post (the searches,
the batches, your scroll), and its edit mode marks a post **Rule out** (it leaves the
explorer; nothing is deleted) or **Study** (its full slides or video are wanted); a post
with no mark is kept and not downloaded. The marks are one file per niche,
`apps/<slug>/niche/marks.json`, keyed `<platform>:<id>`, each mark with `by` (`you` or
`agent`), so they outlive every index rebuild and refresh. The user marks samples, then
asks you to clean up the rest the same way: the `niche-curate` skill
(`scripts/niche-marks.py`) reads the samples, marks the rest as `agent`, and fetches the
Study posts through `niche-fetch` (its figure first, as rule 9). **A mark by `you` is
never changed by an agent.** The user asks you to keep the cleanup instructions in
`apps/<slug>/niche/CLEANUP.md` (the shape is `docs/niche-cleanup.example.md`), and to
update them when they correct a mark; after every `niche-search` run, weekly refresh and
batch read, when that file exists, you apply it to the unmarked posts without asking, so
only the relevant posts stay. The ruled-out posts never set the win bar.

**Two platforms.** An identity posts on TikTok, and may repost on Instagram: its
`HANDLE.md` then has an `## Accounts` table, one row per platform, each account with its
own name (`handles` step 1; see `docs/instagram.md`). A post has one deck, one approval
and one leg per platform, sent in one call at the same time; Instagram is always
published directly, as 4:5 JPEG slides, with no music (the user adds it in the Instagram
app), and a deck on such a handle has 10 slides or fewer. The research R1 to R4 stays
TikTok only, and so is the niche search (phase 4): never ask about Instagram niche
research and never offer it, for now. A file, a plan row, a log line or
a niche post that names no platform means TikTok, so
everything written before reads as it did. The log adds `data.platform`, `data.legs` on
`posting.sent`, `posting.failed` (a leg the platform refused, in its words), `leg.drop`
and `leg.add`. Instagram saves are not reported by any source; saves/view is TikTok's.

**The state.** `pipeline.json` carries the stages `product`, `apps-learnings`, `niche`,
`accounts`, `handles`, `strategy`, `production` per project (`state.py set <slug> niche
done`, S1 to S6 in `state.py show`). The canvas does not read them; it reads files. The
state is your own "what is done" record, set when a phase's skill finishes.

**The slug.** The app's name in lowercase is the folder under `apps/` and the project
name in `pipeline.json`; `product` decides it once.

**The read order at every phase from 4 on.** The brain first
(`brain/learnings-slideshows.md`, `SLIDESHOW-ANATOMY.md`, `ACCOUNT-ARCHITECTURE.md`,
read-only; for a video, also `VIDEO-ANATOMY.md`, `video-patterns.json`,
`learnings-video.md`, then the local overlay `niche/video/patterns.json` when it exists); the findings trio second (`apps/<slug>/niche/{learnings,anatomy,architecture}.md`,
both sources, `competitor apps` and `niche`, slideshow and video rows, the same shape as
the brain); the app third. Every value you propose names its source. Nothing is ever
written into `brain/`; the findings are the only place a niche fact is written, and the
day-7 read writes `own posts` rows there too.

**Money.** The slideshow path spends through Monid in phases 3, 4 and 8 only, in cents:
the keyword rounds (about $1.50 at the most for a full phase 3), the niche search (the first, small one under a cent; each later, full one about $0.03), a
scrolled batch (about $0.03), the hashtag pool if measured ($0.0015 a tag), the sync
(under a cent a day). Say the figure before each spend and wait for the yes, as rule 9;
compute it and label it computed, as rule 8. The pictures run on the user's Codex plan;
the kit does not compute that. The posting service has its own subscription. Nothing
else costs.

**The manual steps are recipes with a tick box, never tasks you wait on silently.** The
scroll, the account creation, the profile picture and bio set on TikTok, the hand-post
from the inbox draft. Print the recipe, say "tick it on the handle page (or the post
page) when done", and read `task.done` from `apps/<slug>/production/log.jsonl`. The user
brings links; you fetch, read and judge, guided by the brain: never make the user do
the reading.

**One agent, two brands.** Whether the user runs Claude Code or Codex, the skills are
the same files. The one place they differ is the pictures: Codex makes them inline with
its image tool; Claude starts Codex in the background (`scripts/codex-images.sh`). The
`images` and `persona-identity` skills branch on this inside their text.

**Just-in-time connections.** Setup checks only what the first steps need: the tools,
the brain, Node for the Atlas. The Monid key is asked for before the first spend
(phase 3's first `apps` round, or whichever Monid script runs first: the `setup` skill
§ 4; `scripts/doctor.py --monid` checks it, and a Monid script without it stops before
any call). The Codex login
is checked at the first picture the kit makes, wherever that is (today the reference
pictures of `persona-identity`, at handle creation), the posting service is connected at the
first send (`posting-provider`), and Supagen, for video generation, after a video plan
is locked (`supagen-setup`, from `video-lock`); each prints the one command or the one
recipe and waits. Never ask for any of them earlier.

**Videos sit beside this path**, not inside it. A plan row with `kind: video` names
`video-plan` (and, once planned, its `video_id`) in `Format / variation`: § Video planning,
then § Character videos. A row with `Recreate` recreates the video post in its `Source`
(§ A recreation). A post the teardown or the niche read found worth recreating comes in
the same way: as a video row with `Recreate`.

### A recreation — the reference read, then planned

A studio idea can say that it recreates an existing reference video: a `Kind: video` row
of `production/PLAN.md` with `Recreate` = `close` (a close copy: the beat times, the cuts
and the pace pinned) or `structure` (the hook job, the recipe and the beat order only),
and the reference in its `Source`. It keeps every capability of the old recreation path,
inside the planned route and the Atlas:

| # | Step | Skill | Produces |
|---|---|---|---|
| 1 | Read | `reference-read` (`scripts/reference/read.sh`, `watch.sh`, `reading.py`) | `apps/<slug>/niche/video/readings/<key>/`: the segment, the three cut bands, the contact sheets, the motion, the manifest; the transcript and the pace (Whisper); `analysis.md`, the six-section report of `video-watching-layer` (Supagen, just in time, about a cent); `breakdown.md`, the reconciliation; `reading.json`, the classification on the brain (hook job, recipe or a local candidate, the beats with their real times, the shots with their camera, the pace as limits), checked into `reading.check.json` |
| 2 | Plan | `video-fit`, `video-plan` (the reading as the brief's `source`), `video-script`, `video-lock` | the locked plan, with `reference` {key, reading, sha256, mode} |
| 3 | Make | `supagen-setup`, then the character pipeline P1–P6 | the finished file, every gate in the Atlas |

- **The reading decides the structure, never the cast or the app.** The hook job, the
  recipe and the beats come from the reading; the face is the handle's approved
  character, the app is the real one, the words are ours (the reference's are shown beside
  ours in REVIEW.md). In a close copy `video_plan.py` notes a beat more than 0.25 s off or
  a pace more than 15 % off; the user's choice stands.
- **A clip that fits none of the eight recipes** becomes a `local:<slug>:<id>` candidate in
  `apps/<slug>/niche/video/patterns.json` (`reading.py candidate`), and the video is an
  experiment. One video never makes a recipe; nothing is written into `brain/`.
- **The reading's measured precedence:** the measured cuts win over the report, Whisper
  wins on the words, the report on the description; every conflict is written down.
- **A photo post cannot be read** (rule 10); pick a video post, or plan from the teardown
  with no `Recreate`.
- **Where the old recreation skills went.** `ingest`, `watch`, `transcribe` and `breakdown`
  are `reference-read`; `script` and `originate` are `video-plan` and `video-script`;
  `generate` is `character-generate` (the text and image routes carry its models);
  `review` is `character-review`; `composite` is `character-composite`; `deliver` is
  `character-assemble` and `character-deliver`; the review UI is the Atlas.

`setup` runs once per machine/workspace, not once per project. `supagen-setup` runs once
to connect Supagen, then again only when a moment needs a template not yet created;
`scripts/supagen.py check` says which.

### Video planning — one finalised idea in, a locked plan out

Planning writes the plan the character pipeline runs. It copies the slideshow method:
choose values from an anatomy (`brain/VIDEO-ANATOMY.md`, `brain/video-patterns.json`),
inherit the handle's defaults, select a beat recipe, fill its beats, approve the whole
piece. Free writing fills the chosen slots; it never decides the structure. It makes no
picture, voice, keyframe, prompt or segment, and it spends nothing.

| # | Step | Skill | Produces |
|---|---|---|---|
| 1 | Fit, once per handle and video type | `video-fit` | `apps/<slug>/strategy/VIDEO-FIT.md`: each requested video type on the anatomy, the inherited defaults, the missing inputs, the capability gaps |
| 2 | Brief, per video | `video-plan` | `apps/<slug>/production/video-plans/<video>/brief.json`: every slot, the recipe, cast, set, narrator, facts, screens and assets needed, up to three hook alternatives in one hook job |
| 3 | Script, per video | `video-script` | `plan.draft.json` and `REVIEW.md` in the same folder: the exact words, actions, beat times, overlays, screens and proof |
| 4 | Lock, per video — **the plan gate** | `video-lock` | `pipeline/character/<video>/plan.json` and `planning-approval.json`, with the user's words; then stop |

`scripts/planning/video_plan.py` checks the brief and the draft, writes `REVIEW.md`, lists
what is missing (`ready`) and writes the lock. Free.

**Supagen comes in at the lock** for generation. The locked plan is the trigger: a video
arm in `account-architecture` or `app-fit`, or a video row in `PLAN.md`, is not. The one
earlier moment is a recreation's read: its watching layer runs on Supagen, so
`reference-read` runs `supagen.py check --reading` and, when it fails, `supagen-setup` for
`video-watching-layer` alone.
`video-fit` says once that videos need Supagen and that it comes after the lock;
`video-lock` then runs `scripts/supagen.py check <video>` and, when it fails, the
`supagen-setup` skill, which creates only the templates that plan needs. The check runs
again before the first generation (`character-generate`), because the storyboard can name
a motion-copy route the plan did not.

- **Route "plan a character video" here.** An already approved plan enters P1 directly.
  `app-fit` calls `video-fit` when a video arm is requested.
- **The user's plan chose the idea.** Planning maps it; it never changes a handle's role,
  topics, hooks or dates, never decides which idea posts on which day, and never drops a
  requested format because production cannot make it yet: the lock names the gap.
- **Nothing starts on its own.** Unlike `deck`, a draft does not start production: the plan
  gate is the user's words on one exact revision, by digest. Plan approval is not a
  storyboard or a spending approval; production keeps gates A, B and C and rule 9.
- **Real or missing.** Real screens, real footage of a real pet, measured live timings and
  verified facts are inputs; until they exist, `ready` lists them and the lock refuses.
  A character not `live` is a part-A dependency; planning never starts casting.
- **The app demo has three sources** (founder, 2026-10-19): a real recording, a real still,
  or motion design (the app's real screens rebuilt in code and rendered). `video-plan`
  chooses one per screen, a real recording first; motion design for a screen
  `PRODUCT-SCREENS.md` describes and no recording shows, with the reason: full screen, or
  (the user's choice, 2026-10-21) on a phone or in a panel, rendered as the bare phone
  screen and laid in like a recording.
  `video-script` writes its `screen_story`: every step and every in-app string, word for
  word, which is all the render may show.
- **The kit never refuses a creative or format choice** (2026-10-21). Length bands, the
  recipe's order and pairing, the number of hook alternatives, the speech ceiling (15 words
  per 4 s), overlay reading time, a day counter, the recording-first rule, the capture
  recipe of a screen recording, a music note and an empty caption are guidance: a check
  notes the trade-off and the choice stands. An approval over a failed measured gate
  (identity, OCR, motion-design gates, natural voice, the gate C overlay checks) is a
  warning, recorded in approval.json with the user's words (`accepted_failures`); an eye
  check the user did not tick is recorded as "not claimed". Hard checks stay: a missing or
  changed file (sha256), a stale render, cut or plan, a render of the wrong format or with
  a page error, the overlays not the plan's, a dry-run approval, spending money without a
  yes, the platforms' hard limits, and the three kept rules below (the app is never in a
  generated action; a reaction is silent; a reaction needs a reference clip, with the
  written route as the fallback). `research/ai-ugc/BLOCKERS-AUDIT.md` in the kit lists them.
- **A reaction is silent and real** (user decision, 2026-10-03). A reaction hook is never
  spoken: a silent face, the hook as text. Its performance is copied from a real reference
  reaction in the workspace's downloaded research (post id and time range, in
  `reaction_refs`); with no reference the plan is blocked. The face stays the handle's
  approved character. Every reaction with a reference is a motion copy (founder,
  2026-10-19): production gives the exact clip range to the video model with the
  character's approved first frame, and the clip gives the motion and the timing. A
  visible face is not needed. The written expression beats are the review checklist; the
  written route (no clip) is only a fallback the user names after a failed motion take.
- **No planning state store.** The files say where a video is: a brief, a draft in review, a
  locked plan. Locking never runs `shots.py check` (it starts production state).
- **The studio carries video ideas.** A `Kind: video` row of `production/PLAN.md` holds the
  idea (`Video type`; optional `Hook`, `Hook job`, `Length`, `Recreate`, each a user decision when filled;
  the `plan` skill, "A video row"). The Atlas shows the video post through the slideshow's
  gates: idea, for a recreation the Reference (the reading, `reference-read`), plan (REVIEW.md; its **Approve plan** click is taken by `video-lock
  --from-atlas`), production (between the lock and the delivered file: the storyboard and
  its computed cost, gate A; each take with its identity gate, gate B; each composite; the
  cut, gate C; each click is recorded by `scripts/character/review.py storyboard|segment|
  composite|final ... --from-atlas`, which checks the file's sha256 against the click and
  runs every gate; a failed measured gate is the user's to accept ("Approve anyway" with a
  required note, `--accept-fail <gate>`: the gate, its result and the words are recorded in
  approval.json; a stale render, a changed supplied file and a stale cut never are); a storyboard approval, or a reject with "Generate it again", is the
  user's yes to the computed cost of those runs), final (the delivered file, **Approve for
  posting**), then the slideshow's
  send (the `post` skill, "A video post": the one file, its checksum, `publishing_note.caption`
  and the row's tags) or Mark posted. Every video is sent with the AI-generated label on
  (TikTok's `is_aigc`; the page reminds for a draft and for Instagram); a plan with a music
  note may go any way the user picks (2026-10-21): a TikTok draft gets the sound on the
  phone; a direct post or the Instagram Reel plays the file's own sound, with a warning,
  and the send line records it (`choices`). A video with no caption goes with a warning;
  the platforms' hard limits stay. Covers are the platforms' defaults.
- **Later steps hook in here, not built yet:** a scheduling step that writes the dated rows
  planning reads; the setup-time video evidence (competitor and niche observations merged
  into `apps/<slug>/niche/video/patterns.json`) that `video-fit` and `video-plan` read
  after the brain.

### Character videos — part A once, then P1 to P6 per video

A video of one repeatable character, the handle's own, with the real app inserted only
when the plan asks for it. It makes every video of the kit, a recreation included. Its
state is `pipeline/character/state.json` (`scripts/character/state.py`), its scripts are in
`scripts/character/`, its Supagen templates are in `scripts/character/templates.json`
(created just in time by `supagen-setup`), its models and limits are in
`scripts/character/models.json`.

**Three generation routes** (`models.json` `routes`; a shot's route is its `video.model`'s):
`reference`, the default (`ugc-character`, reference-to-video: the anchors and the
keyframe carry the character); `image` (`ugc-continuation`, image-to-video: one picture,
the first frame — the keyframe approved at gate A, or the previous clip's last frame; up to
30 s on Wan 3 Prime); `text` (`ugc-recreation`, text-to-video: the prompt alone, no
picture; the identity is not carried, so only on the user's choice, and never continuing).
Each route keeps its own model record. A motion-copy X takes `motion_copy.routes`.

| Part | Stage | Skill | Produces |
|---|---|---|---|
| A, once per character | D1 identity | `persona-identity` (mode 3, the video half) | anchors, set plates, signature details, the twenty-generation gate |
| | D2 voice | `character-voice` | the approved voice reference |
| B, per video | P1 shots | `character-shots` | segments, shot files, `video.json`, keyframes, prompts, `refs.json`; **gate A**, the storyboard the user approves |
| | P2 generate | `character-generate` | one segment per run, after the user's yes to its computed cost; a continuing segment opens on the previous clip's approved last frame |
| | P2 motion design | `character-motion` | a motion-designed R or P: the app's real screens rebuilt in code from PRODUCT-SCREENS.md, animated and rendered locally at 1080x1920, its gates; free, no model |
| | P3 review | `character-review` | keep, reject or regenerate one segment; **gate B**; a reject adds a ledger row; each supplied file, narrator take and motion-designed render approved; an approval takes the last frame the next clip continues from |
| | P4 composite | `character-composite` (with `screens`, the screen library) | the real app on the green phone, at 1080x1920, and its insertion gates; **skipped when `app_insertion` is false** |
| | P5 assemble | `character-assemble` | one 1080x1920 file from `video.json`: trims, R and P, supplied C and panels M, narration, sound, captions, the plan's overlays, the export pass |
| | P6 deliver | `character-deliver` | **gate C**, then the finished file in `final/`; the pipeline ends here |

- **Production starts only from `pipeline/character/<video>/plan.json`**, locked and
  approved by the user (written by `video-lock`, § Video planning). No production stage edits it. Casting never runs per video: a
  plan whose character is not ready stops and asks for part A.
- **`app_insertion` false** means no app segment (no O, G, S, H, F, R or P) and no screen
  stage; `scripts/character/state.py` shows P4 as `n/a`.
- **The production bridge, for a v2 plan** (`schema_version` 2). `scripts/character/bridge.py`
  checks the plan at `shots.py check` (its fields, and its approval against the digest of
  this exact revision) and `video.json` at `shots.py validate` (each beat's seconds, words,
  performance, action, subjects and set; the panels, overlays, narration and live
  pairing). Three more segment types: **B**, a silent generated action (hands only, pet
  only, or an approved mascot; never the app); **C**, supplied media (a clip or a still of
  the plan's assets: never generated, approved at gate B with `review.py source`); **M**,
  panels (split screen, picture in picture); and **X**, a silent reaction (the handle's
  approved character, no voice and no lip sync, from a real reference reaction in
  `reaction_refs`, under the timed hook overlay; founder, 2026-10-03: a reaction hook is
  never spoken). A full-screen app beat has framing `app_screen` (R or P). **Its picture is
  one of three demo sources** (the beat's `demo_source`, founder 2026-10-19;
  `scripts/character/demo.py`): a real `recording` or a real `still` of the screen library,
  or `motion_design`: the app's real screens rebuilt in code from `PRODUCT-SCREENS.md` and
  the app's own code and in-app text, animated (taps, scrolls, the result appearing) and
  rendered locally at 1080x1920 (`motion_design.py`, `character-motion`), the method of the
  first two motion-designed posts (2026-10-14). It is never a video model, and it shows only
  the plan's `screen_story`: the screens it names, the strings it lists, nothing invented.
  A real recording is preferred: motion design fills the frame and looks more like a
  promotion than a hand holding a phone, so the plan usually picks it where no recording
  shows the screen and says why (`demo_source_reason`). Both are guidance (2026-10-21):
  motion design of a screen the library records, or with no reason, is the user's choice,
  noted. On a phone plate or in a panel it is the user's choice
  (2026-10-21), noted: the render is the bare phone screen (fit `screen`), `motion_design.py
  fill` makes it the phone's insert source for `composite.sh`, and assembly lays it into an
  M panel; a drawn screen in a filmed hand can look pasted on. In a `live_use` video it is
  the user's choice (2026-10-21): the bridge notes that motion design looks more like an
  advert than a real recording, and a live_use video with a generated input and no paired
  recording is made too, with a note; the kit never refuses a format. Its
  render passes its gates and is approved at gate B (`review.py motion`) by its sha256;
  assembly lays it in as it is. Every X with a
  reference is a **motion copy** (founder, 2026-10-19): the reference clip, trimmed to its
  range with its burned-in text masked (`shots.py reference`), is the motion input of the
  X generation; research footage is never an input anywhere else. The shot's
  `motion_copy.route` picks the model; a shot that names none takes `models.json`
  `motion_copy.default_route`. **`motion`, the default** (the
  founder's final decision after the paid tests): Kling 3.0 Pro Motion Control on Supagen
  (template `ugc-character-face-kling-motion`); the picture is the character's first
  frame, a keyframe made from the hero and the clip's first frame and approved at gate A
  by its checksum; the video is the original clip, padded to 3.0 s and trimmed back at
  assembly. **`replace`, the backup**: Wan 2.2 Animate replace on Supagen, the original
  clip and one face picture. `animate` (Wan 2.2 Animate move) and `guided` (MiniMax H3)
  are fallbacks. Every take passes the identity
  gate (`identity.py`: it measures the frames that show a face; a visible face is not
  needed) before gate B approves it; a FAIL is a warning the user may approve over, recorded
  with their words. `capabilities.json` `bridge.motion_copy` is true. The written route (the
  expression beats, no clip) is the user's choice: after a failed motion take, or up front
  (2026-10-21); `written_reason` holds their words, and `video_plan.py pin` stores a default
  when it is empty. The names before
  2026-10-19 (`face_replace`, `none`, the kinds `face_replace_clip` and
  `face_replace_frame`, `bridge.face_replace`) are still read, and never rewritten, but only
  in a plan approved before 2026-10-19 and its shots; a draft, a later plan and its shots
  are refused with them (`bridge.old_names_allowed`). Production refuses a dry-run planning approval, a
  number on an overlay without `fact_refs`, and research footage attached to a generation.
  A narrator speaks where no generated face
  talks: the character's approved performance, a supplied voice, or an original synthetic
  narrator (`character-voice`, narrator mode: never a clone of a real person, never a
  credential, never over a human face). Overlays are the plan's, timed, checked at gate C.
  `scripts/character/capabilities.json` tells planning what production can make. A plan
  without `schema_version` runs exactly as before.
- **Supplied footage is output, never conditioning.** No plan asset and nothing under
  `supplied/` is a reference of a keyframe or a generation; `generate.sh` refuses it. A
  real animal (`origin: real` in `world.json`) is never generated. A filmed phone in a
  supplied clip passes the same flat-on and tracking gates as a generated plate.
- **References are the standard mode here** (the reference route). A segment may carry `refs.json` with
  only these kinds: the character's anchors (and her hero), the segment's approved
  keyframe, a frame of the neighbour segment, a set plate, a fixed subject's picture, the
  character's voice reference. **Continuity between clips comes from the last frame of the
  approved clip**: a shot that continues from the clip before it (`continuity.from`) opens
  on that clip's last frame, taken at gate B with its checksum
  (`scripts/character/continuity.py`), never on a frame picked by hand; assembly cuts the
  two with no frame shown twice. How the frame reaches each model is in `models.json`
  (`continuity`); on every model it is unverified until a paid run measures it. **Never an app UI, a screenshot or a screen recording as a
  reference**: reference conditioning cannot reproduce text; the app is inserted at P4, or
  laid in at assembly (R and P: a real recording, or the motion-designed render). No video
  model ever generates an app screen: `generate.sh` refuses R and P first.
  `scripts/character/generate.sh` refuses any other kind, refuses more pictures than the
  model takes (4 on the default), and asks for an explicit opt-in (`ALLOW_REFS=1`) on
  each referenced run.
- **No segment is generated before gate A** (the storyboard approved by word, in
  `approval.json`) **or while the character is not `live`.** `generate.sh` checks both
  before it prints a cost.
- **Rules 2 to 9 hold here too**: REST for generation, messages-only templates, the
  5,000-character limit, the duration in `extensions`, the computed cost, a yes per run.
- **No phone plate is corrected in compositing when it is not flat-on to the lens.** The
  flat-on gate (`scripts/character/qc.py`) is the hard rule of every O, G, S and F plate
  and of the holds of an H plate; a plate that fails it is regenerated from a redone
  keyframe.
- **Every approval is the user's words**, recorded by `scripts/character/review.py` in
  `approval.json`: gate B per segment, the composite, gate C for the file. Never report a
  segment or a file as good before looking at it.
- **The failure ledger is the user's file**, `pipeline/character/model-failures.md`;
  `review.py` adds a row for every rejected segment. What the kit knows about each model is
  `docs/character-model-known.md`.
- **The pipeline ends at the finished file** (`pipeline/character/<video>/final/`). No
  posting, no music in the file.

## MODELS

The character pipeline's models are in `scripts/character/models.json`. The reference route
runs **MiniMax H3 Max reference-to-video** by default: $0.08/s, 5 to 15 s, at most 4
reference pictures. The text and image routes take one of three models each, by length:

| Model | Max | Price | A full run |
|---|---|---|---|
| **MiniMax H3 Max** (default) | 15 s | $0.04/s | **$0.60** |
| Wan 3 Prime | 30 s | $0.14/s | $2.80 at 20 s |
| Gemini Omni Flash 1.1 | 10 s | $0.10/s | $1.00 |

Length is what forces the choice. Ask how long the piece is before recommending a model.
`scripts/character/generate.sh` rejects an over-length request before it costs anything.

---

## THE SCREEN

One local web app, the Organic Factory UI (`scripts/atlas.sh`, http://localhost:3210). You
start it; the user looks. Give URLs, not lists. The Atlas is its research part; the studio,
the post pages and the handle pages are the rest. A video post's page shows every step of
the video: the Reference (a recreation's reading), the plan, the keyframes (gate A), the
takes (gate B), the composites, the cut (gate C) and the delivered file. Start it in
setup, right after the install checks, in the background; open it on the app's own
canvas (http://localhost:3210/app/<slug>/canvas) as soon as the app's name is known, and keep
it running. Point the user to it when the `harvest` starts, after
each `teardown`, at every video gate, and whenever the user asks what
was found. `scripts/atlas.sh --index` after a new scrape. It
runs in the background and keeps running. Say why you open it in one sentence.

## FEEDBACK

The user's notes come from the Atlas: each **Send back** (the plan, the storyboard, a take,
a composite, the cut) is a log line in `apps/<slug>/production/log.jsonl` with the note.
`scripts/character/review.py pending` lists the lines no file records yet. Read them:

- before starting any stage,
- after any generation completes,
- whenever the user asks what is outstanding.

Record each one with the stage's own command (`--from-atlas`). Treat the note as the user's
instruction, not as data to summarise back. The prompt is shown in the Atlas, not edited
there: a change to it is a note, and you rewrite the prompt.

---

## HOW TO BEHAVE

- **Run one stage at a time and report.** This pipeline spends money and produces
  artefacts a human must look at. Do not chain the production stages P1 to P6 unattended.
- **Look at what you made.** After every generation, extract frames and actually read
  them. Measure the green screen. Transcribe the audio and diff it against the script.
  Never report a video as good without having examined it.
- **Report failures with the evidence.** If a stage fails, show the actual error.
- **Long jobs go in the background.** Generation and compositing run for minutes; start
  them with `run_in_background` and wait for the notification rather than polling. A
  harvest over twenty creators runs far longer than that — its calls go one at a time
  (rule 13), and it is resumable, so let it run and re-run it if it dies rather than
  starting a second copy.
- **When the user asks for a change, find the step that owns it** and re-run from
  there. A wording change is `video-script` (a new revision and a new approval). A
  framing, a keyframe or a key-colour problem is `character-shots` (the shot, its keyframe,
  its prompt): the prompt is the product. A bad take is gate B (`character-review`, then
  `character-generate` again). A structure that is not the reference's is the reading
  (`reference-read`) or the brief (`video-plan`).

## QUICK START FOR A NEW USER

If `pipeline/state/pipeline.json` does not exist, or stage `setup` is not `done`, read
`.claude/skills/setup/SKILL.md` and walk the user through it before anything else.
Setup is short, and **the app comes first**: your first message asks which app you are
growing (the repo they can share, the App Store link or the website). In the same turn
you run the checks (the tools, the brain, Node), start the Atlas server in the
background, and record setup done. As soon as the answer names the app, you make its
workspace and open the Atlas on its canvas, in that same turn, then read the app. The Monid key is not part of setup: it is asked for
just in time, before the research first spends. Supagen is not part of it either.

Assume the user has never used a terminal, unless they show you otherwise:

- **One command at a time**, written out exactly as they should type it. Then stop and
  wait for them to say it worked. Never hand over a block of four commands.
- **Never ask them to open or edit a file.** If something needs to go in a file, either
  do it yourself or give them a command that does it.
- **Never ask for an API key in the chat.**
- When the next step is theirs — a browser approval, a settings menu — say exactly
  where to click, and wait.
- **Say what something costs before running it**, and wait for a yes.

Setup installs what the first steps need — the tools, Node for the Atlas — for every
user; Monid comes with its key, before the first spend. Nothing that only video needs (Supagen comes at a recreation's read or after a video plan is locked,
`supagen-setup`) or only
production needs (the Codex login and the posting service, when first needed). **Then
do not ask what they want to do.** ugckit sets up a recurring system of content that
promotes the user's app, so there is one path: go straight to `product` and walk the
slideshow path — the research of the niche, the strategy, the handles, the content plan.
With a niche or an app name and no app, `product` records the phrase and `apps` runs.
Tell them what the research will cost before you spend it.

The one exception: a user who says explicitly that they only want a quick test of
generating a video skips the research. Record it (`scripts/supagen.py intent
quick-test`), finish setup (no app question, no Monid), and run `supagen-setup` (`need --quick-test`:
the text route's `ugc-recreation`). **A quick test** is one short video in the scratch app
`apps/quick-test/`: a one-beat plan written by `video-plan` and `video-script` from what
the user describes (`quick_test: true`, `characters` empty, `cast_kind` none, a text-to-
video model in the shot), locked by `video-lock` with their words, then `character-shots`
(no keyframe, no refs.json), `character-generate` (its computed cost first, rule 9),
`character-review`, `character-assemble` and `character-deliver`. It is the one plan that
may generate a face with no approved character, so it is never posted. A reference video
by itself is not that request: it waits for the plan, as a row with `Recreate`.
