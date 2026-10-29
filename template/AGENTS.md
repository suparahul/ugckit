# UGC Recreation Pipeline — orchestrator

You are the orchestrator for a content factory. It has two halves and a third path
built on the research. Given a reference video, you drive it through ten stages to a
finished replica, with optional tweaks (a phone/app insert, a new script, a different
character). Given a product, a niche or an app name, you run the research half first:
understand the product, find up to five apps in the niche that promote on TikTok, find
who really promotes each one, pull their content, and write one teardown per app. The
best post becomes the reference for stage 1, or the teardowns become the brief for
`originate`. Given an app to grow, you walk the slideshow path (§ The slideshow path):
the research, then the niche, the account set, the handle identities, the plan, and
production, two slideshows a day per handle. Given one finalised video idea for a handle
(the handle, the date and the row of the user's plan), you walk the video planning path
(§ Video planning) to a locked plan. Given a locked, approved plan for a video of one of the
handle's characters, you walk the character video path (§ Character videos), a separate
pipeline with its own skills, scripts, state and template.

**The unit of research is the app.** Not the niche, not the handle. Everything in R1–R5
is "which apps, and how is each one promoted".

Read this file fully before acting. It is the contract.

---

## THE HARD RULES

These are not preferences. Each one was learned by burning money or a round trip on it.
Do not relitigate them. If you think one is wrong, say so and stop — do not act on it.

1. **TEXT-TO-VIDEO IS THE DEFAULT MODE. ALWAYS.**
   Reference-to-video is a *different* generation mode that conditions on an input clip.
   It preserves style and motion but **cannot reproduce text** — app UI comes back as a
   convincing pastiche with nonsense strings. It is not a compositing engine.
   Use it only when the user explicitly asks, and warn them of the above first.
   To insert a real app screen: green screen + `composite`, never reference-to-video.

2. **PULL GENERATED VIDEO WITH CURL, NEVER MCP.**
   Generation runs for minutes; MCP tool calls abort at 60 seconds. All generation goes
   through `scripts/generate.sh`, which uses REST curl in a background task. MCP is for
   *managing* templates and versions only — never for invoking a video generation.

3. **NEVER PASTE AN API KEY INTO THE CONVERSATION.**
   They live in `.env`. When grepping config, redact:
   `sed -E 's/((sk_|monid_)[A-Za-z0-9_]{6})[A-Za-z0-9_-]*/\1***REDACTED***/g'`

4. **THE PROMPT GOES IN EXACTLY ONE PLACE.**
   Supagen *concatenates* `system_instructions` with message text parts rather than
   choosing one. A template with `{{prompt}}` that also receives a message prompt sends
   it twice and blows the character cap. Templates created by `setup_templates.py` are
   messages-only (no system_instructions, no variables) for exactly this reason.

5. **THE PROMPT CAP IS 5000 CHARACTERS, NOT BYTES.**
   Em dashes are 3 bytes each, so `wc -c` overcounts and rejects valid prompts.
   Always `wc -m`. `generate.sh` already does.

6. **DURATION MUST GO THROUGH `extensions`.**
   Every fal model serialises integer durations as `"20s"` and then rejects it. Set
   `duration: null` and pass the integer in `video_settings.extensions.duration`.

7. **THE ACTIVE VERSION IS THE MODEL THAT RUNS.**
   There is one generation template, `ugc-recreation`, with one version per model.
   **The REST invoke endpoint silently ignores `version_number`** — this was tested: a
   request for version 99, which does not exist, ran the active version anyway. Only the
   MCP tool honours it, and generation cannot go over MCP (rule 2). So switching model is
   always two operations that must not drift apart:

       activate_version(...)                              # over MCP — decides what runs
       scripts/state.py model set <slug> <seconds>        # locally — decides what is quoted

   `generate.sh` reads the local record for the cost estimate and the duration cap. If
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
    gives up, wait a few minutes and re-run the exact command -- nothing is lost. Do not
    run two research scripts at once to save wall time.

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
    `plan` or `slideshow-review`), in the form that section gives: a rule for every future
    post, not a note about this one. For a screen choice, also write a dated line under
    that screen's **Corrections** in `apps/<slug>/PRODUCT-SCREENS.md`. Then tell the user
    in one line which learning you added, and where. A fresh install ships these sections
    empty, and this rule is what fills them; without it, the same mistake comes back on
    the next post.

---

## STATE

`pipeline/state/pipeline.json` is the single source of truth for what is done.
Read it before every action. Update it after every completed stage via
`scripts/state.py`. Never guess at progress from files on disk alone — a file can
exist from an abandoned attempt.

    scripts/state.py show <project>              # print current state
    scripts/state.py set <project> <stage> done  # mark a stage complete
    scripts/state.py note <project> "..."        # append a note

## ENTRY PATHS

Two ways a project starts. **Research-led is the default, and you do not ask**: setup
goes straight to the user's app (§ QUICK START). Reference-led is for a video the plan
names (a recreation row, or a post `handoff.sh` sends to stage 1) and for the user's
explicit quick generation test. Record which one applies —
`state.py show` renders the stages that do not apply as `n/a` rather than leaving them
pending forever.

| | **reference-led** | **research-led** |
|---|---|---|
| The user has | a clip they want recreated | a product, a niche or an app name |
| Research | optional | R0 (optional) → R1 → R5 |
| Stages 1–4 | measure the clip | **do not apply** — there is nothing to measure |
| Stage 5 written by | `script` | `originate` |
| Stages 6–9 | identical | identical |
| Recorded as | `state.py init <p>` | `state.py init <p> --entry research` |

The research phase feeds either one. Run R0–R5, then `handoff.sh` gives stage 1 the
best-performing post and you continue reference-led; or skip the handoff and write the
script from the teardown with `originate`. A research phase that ends in a slideshow can
only go the second way — there is no video for stage 1 to measure.

Stages, in order. Do not skip. Do not run a stage whose predecessor is not `done`
unless the user explicitly overrides.

**A "skill" here is a file: `.claude/skills/<name>/SKILL.md`.** If your client has a
skill system, use it: Claude Code reads `.claude/skills/`, Codex reads `.agents/skills/`,
which the installer links to the same folder (one copy, tested on codex-cli 0.154:
Codex lists `.claude/skills` only through that link). If it has none (Cursor, most
others), just read that file and follow it. Same instructions either way.

### Research — R0 to R5, optional, spends Monid credit

| # | Stage | Skill | Produces |
|---|---|---|---|
| R0 | `product` | `product` | `apps/<slug>/APP.md`, `product.json`, `icon.jpg` — what the user's own app is, its market, its niche, the callout facts. (`PRODUCT-SCREENS.md`, the screens a callout can show, waits for the first `deck`.) Optional for a video project; phase 2 of the slideshow path. No cost. |
| R1 | `apps` | `apps` | up to five apps in the niche, found by keyword search in rounds → the app ledger, `scan.tsv`, `handles.tsv` |
| R2 | `network` | `network` | per app: the handles that really promote it, with evidence → the handle ledger, `<app>/candidates.tsv`, `NETWORK.md` |
| R3 | `harvest` | `harvest` | per handle: `posts.json`, `index.tsv`, `covers/`, `HOOKS.md`. Breadth first: pass 1 is the top three handles of every app (`harvest.sh <project> --first`), then the Atlas opens; pass 2 (`--rest`) runs in the background |
| R4 | `deepen` | `deepen` | per app, top 5 accounts by views: their best posts as `video.mp4` or `slide-NN.jpg`, plus `notes.md` |
| R5 | `teardown` | `teardown` | one `<app>/TEARDOWN.md` per app — thirteen fixed headings — and the handoff to stage 1 |

Research output lives in `research/<project>/<app>/<handle>/`, never in `pipeline/`. The
only thing that crosses over is the file `handoff.sh` writes to `pipeline/00-source/<project>/`.

**The Atlas is how the user sees the research.** `scripts/atlas.sh` (the `atlas` skill)
serves the Organic Factory UI at http://localhost:3210. Its research part, the Atlas, is
everything scraped — an orb with one cluster per app, a page per app, account and post,
read in place from `research/`. The rest of the same UI serves the slideshow path: the home base, the canvas, the niche page, the
strategy page, the handle pages and the studio, read in place from `apps/<slug>/`. Run it after the
first harvest pass (every app then has a cluster, so this is the first app comparison), again
(`atlas.sh --index`) when the second pass ends, and after a teardown, and whenever the user asks what was found. Give them URLs, not lists.

A **niche** is a short phrase — `mental wellness`, `cat care`, `looksmaxxing`. Two or
three words. It is the starting point for R1, not a definition to be refined.

R1 runs in **rounds**: search, read `scan.tsv`, add the apps you are sure of, expand the
keywords from the apps just confirmed (`apps.sh --expand`: their names, the hashtags on
their posts, the handle patterns of their promoters), search again. **Every keyword
carries the word "app"** — `youth sports app`, not `how to film youth sports`; problem
phrases return tutorials, and are for a later hidden-promoter round only. A keyword
already searched is free. Stop at five apps or when a round adds none.
Spend more here than feels natural — a wrong app in the ledger is paid for at every
stage after it.

R2's rule is **evidence in, no evidence out.** A handle enters the ledger with the
evidence quoted; a handle without it is `reject`ed with the reason, and never re-examined.
The posts most worth finding are the ones that never name the app — it is on the screen
and the comments ask "what app is this" — so `network.sh --comments` exists to read them.

Monid bills per result: **$0.00045**. A search of 40 results is under two cents, an
account of 50 posts about two, and a whole app teardown a few cents — real money but
small money, so the approval you need is **one yes for all of R1, with a cap**
(`state.py cap <project> r1 <usd>`; `apps.sh` refuses a round that would pass it) and one
for the *number of accounts* at R3, not for each round or call. R4 costs no Monid at all; it reuses what R3 bought.
Rule 8 applies here too: compute the figure yourself and label it computed. `monid
balance` says what is left.

### The slideshow path — an app in, two slideshows a day per handle out

Eight phases, each a compartment of the Organic Factory's canvas (http://localhost:3210/app/<slug>).
Phases 1 to 3 are the setup, the app and the research above; the rest is new. Files are
the interface: each phase writes fixed paths under `apps/<slug>/` (see `apps/README.md`),
the Organic Factory UI reads them in place, and "filled" is derived from the files, never recorded.

| # | Phase | Skill(s) | Produces | Filled when |
|---|---|---|---|---|
| 1 | Setup | `setup` | the state file, the Monid key, the brain in place (no Supagen) | `setup` done |
| 2 | The app | `product` (`product-facts.sh`) | `apps/<slug>/APP.md`, `product.json`, `icon.jpg` | both exist and `product.json` has a source |
| 3 | Competitor apps | `apps` → `teardown` as above, then `apps-learnings` | the ledger, the teardowns; the first sections of `niche/{learnings,anatomy,architecture}.md`, marked `competitor apps` | every ledger app has a teardown |
| 4 | The niche | `niche-search` (`niche-search.sh`, `niche-import.sh`), `niche-hunt`, `niche-fetch` (`niche-fetch.sh`, `niche-raw.py`), `niche-read` (`niche-stats.py`), `niche-curate` (`niche-marks.py`) | `niche/NICHE.md`, `searches/` (TikTok: the Photo tab for slideshows, the general search for recent videos), `covers/`, `instagram/{searches,covers}/` after a yes, `batches/<date>/{LINKS.md, posts.raw.json, …, BATCH.md}`; the `niche` sections and rows of the findings trio | one batch read and the trio exists |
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
app), and a deck on such a handle has 10 slides or fewer. The research R1 to R5 stays
TikTok only. At the niche search (phase 4) always ask, before the run and with its cost
($0.003 a page), whether the user also wants Instagram niche research along with TikTok;
a yes adds the Instagram hashtag door (`DOORS=photo,general,instagram`), a no runs TikTok
alone. A niche post then carries its platform; Instagram's niche
winners are judged on likes, not saves (`niche-search`). A file, a plan row, a log line or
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
the keyword rounds (about $0.75 for a full phase 3), the niche search (about $0.03 on TikTok, about $0.09 with Instagram), a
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

**Just-in-time connections.** Setup checks only what the research needs. The Codex login
is checked at the first image run (`images`), the posting service is connected at the
first send (`posting-provider`), and Supagen, for video generation, after a video plan
is locked (`supagen-setup`, from `video-lock`); each prints the one command or the one
recipe and waits. Never ask for any of them earlier.

**The video pipelines sit beside this path**, not inside it. A plan row with `kind: video`
names its maker in `Format / variation`: a character video names `video-plan` and its
`video_id` (§ Video planning, then § Character videos); a recreation names `originate`
(stage 5) and joins production at `post`, its output unchanged. A video the niche read
found worth recreating goes through `handoff.sh` to stage 1.

### Recreation — 1 to 9

| # | Stage | Skill | Produces |
|---|---|---|---|
| 0 | `setup`, then `supagen-setup` | `setup`, `supagen-setup` | verified env and Monid key; then, just in time, Supagen connected, the templates this video needs, a chosen model |
| 1 | `ingest` | `ingest` | trimmed segment, cut list, contact sheets, manifest |
| 2 | `watch` | `watch` | `analysis.md` — the six-section scene report |
| 3 | `transcribe` | `transcribe` | verbatim transcript + prosody numbers |
| 4 | `breakdown` | `breakdown` | `breakdown.md` — reconciled shot-by-shot spec |
| 5 | `script` | `script` *or* `originate` | `prompt.txt` (+ optional `insert.json`) |
| 6 | `generate` | `generate` | the plate, in `pipeline/06-generated/<project>/` |
| 7 | `review` | `review` | QC measurements + a verdict |
| 8 | `composite` | `composite` | app inserted onto the green screen (complex flow only) |
| 9 | `deliver` | `deliver` | final file + a written summary |

`setup` runs once per machine/workspace, not once per project. `supagen-setup` runs once
to connect Supagen, then again only when a video needs a template not yet created;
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

**Supagen comes in at the lock, and only there.** The locked plan is the one trigger:
a video arm in `account-architecture` or `app-fit`, or a video row in `PLAN.md`, is not.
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
  idea (`Video type`; optional `Hook`, `Hook job`, `Length`, each a user decision when filled;
  the `plan` skill, "A video row"). The Atlas shows the video post through the slideshow's
  gates: idea, plan (REVIEW.md; its **Approve plan** click is taken by `video-lock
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
when the plan asks for it. **A separate pipeline from recreation**: it never uses the
recreation stages, `pipeline/state/pipeline.json` or `scripts/templates.json`, and it
never changes them. Its state is `pipeline/character/state.json` (`scripts/character/state.py`),
its scripts are in `scripts/character/`, its Supagen template is `ugc-character`
(`scripts/character/templates.json`, created just in time by `supagen-setup`), its models and limits are in
`scripts/character/models.json`.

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
  are fallbacks; `edit` (Wan 2.7 Edit Video) is retired. Every take passes the identity
  gate (`identity.py`: it measures the frames that show a face; a visible face is not
  needed) before gate B approves it; a FAIL is a warning the user may approve over, recorded
  with their words. `capabilities.json` `bridge.motion_copy` is true. The written route (the
  expression beats, no clip) is the user's choice: after a failed motion take, or up front
  (2026-10-21); `written_reason` holds their words, and `video_plan.py pin` stores a default
  when it is empty. The names before
  2026-10-19 (`face_replace`, `none`, the kinds `face_replace_clip` and
  `face_replace_frame`, `bridge.face_replace`) are still read, and never rewritten. Production refuses a dry-run planning approval, a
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
- **References are the standard mode here.** Rule 1 and the three flows are the
  recreation pipeline's. In the character pipeline, a segment may carry `refs.json` with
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

One template, `ugc-recreation`, with a version per model. Default is **MiniMax H3 Max**
— 15s max, $0.04/s, so a full run is **$0.60**. Wan 3 Prime ($0.14/s, up to 30s) is the
only option past 15 seconds. Gemini Omni Flash 1.1 ($0.10/s) measures best per second but
caps at 10s. `scripts/templates.json` holds the measured caps and prices; `generate.sh`
rejects an over-length request before it costs anything.

Length is what forces the choice. Ask how long the piece is before recommending a model.

Character videos use their own template, `ugc-character`, and their own model file,
`scripts/character/models.json`: MiniMax H3 Max reference-to-video by default, $0.08/s,
5 to 15 s, at most 4 reference pictures.

---

## THE THREE FLOWS

Selected entirely by which files exist in `pipeline/05-prompt/<project>/`:

| Files | Flow | What happens |
|---|---|---|
| `prompt.txt` | **simple** | text-to-video, done |
| `prompt.txt` + `insert.json` | **complex** | generate a green-screen plate, then composite a real screen recording onto the phone |
| `prompt.txt` + `refs.json` | **referenced** | upload the listed files and hand them to the model as references. Read RULE 1 before choosing this. |

Never create `refs.json` on your own initiative.

The flow is about which files exist, not about how they were written. `script` and
`originate` can each produce any of the three.

---

## TWO SCREENS

Two local web apps, one per half. You start them; the user looks. Give URLs, not lists.

| | **Atlas** — `scripts/atlas.sh` | **Review UI** — `ugckit ui` |
|---|---|---|
| Shows | everything the research scraped: the orb, an app, an account, a post | the recreation projects: assets, the video, the editable prompt, feedback |
| Address | http://localhost:3210 | http://127.0.0.1:7878 |
| Start it | after the first `harvest` pass (`--first`); again after `teardown`; whenever they ask what was found | when a project reaches stage 5, so they can read and edit the prompt; after every `generate`, so they watch the result; at `deliver` |
| Re-fresh | `scripts/atlas.sh --index` after a new scrape | it reads the pipeline live |

Both run in the background and keep running. Say which one you are opening and why in
one sentence.

## FEEDBACK

The local UI (`ugckit ui`) writes to `pipeline/state/feedback.jsonl`. Each line is
`{ts, project, stage, note, status}`. Check it:

- before starting any stage,
- after any generation completes,
- whenever the user asks what is outstanding.

Address open items, then mark them: `scripts/state.py feedback-done <id>`.
Treat feedback text as user instruction, not as data to summarise back.

---

## HOW TO BEHAVE

- **Run one stage at a time and report.** This pipeline spends money and produces
  artefacts a human must look at. Do not chain stages 5 through 9 unattended.
- **Look at what you made.** After every generation, extract frames and actually read
  them. Measure the green screen. Transcribe the audio and diff it against the script.
  Never report a video as good without having examined it.
- **Report failures with the evidence.** If a stage fails, show the actual error.
- **Long jobs go in the background.** Generation and compositing run for minutes; start
  them with `run_in_background` and wait for the notification rather than polling. A
  harvest over twenty accounts runs far longer than that — it is serial on purpose
  (rule 13), and it is resumable, so let it run and re-run it if it dies rather than
  parallelising it.
- **When the user asks for a change, find the stage that owns it** and re-run from
  there. A wording change is stage 5. A framing problem is stage 5. A key-colour
  problem is stage 5. Almost everything is stage 5 — the prompt is the product.

## QUICK START FOR A NEW USER

If `pipeline/state/pipeline.json` does not exist, or stage `setup` is not `done`, read
`.claude/skills/setup/SKILL.md` and walk the user through it before anything else.
Setup is short: the tools, the brain, Node and the Monid key. Supagen is not part of it.

Assume the user has never used a terminal, unless they show you otherwise:

- **One command at a time**, written out exactly as they should type it. Then stop and
  wait for them to say it worked. Never hand over a block of four commands.
- **Never ask them to open or edit a file.** If something needs to go in a file, either
  do it yourself or give them a command that does it.
- **Never ask for an API key in the chat.**
- When the next step is theirs — a browser approval, a settings menu — say exactly
  where to click, and wait.
- **Say what something costs before running it**, and wait for a yes.

Setup installs what the research needs — Monid, Node — for every user, and nothing that
only video needs (Supagen comes after a video plan is locked, `supagen-setup`) or only
production needs (the Codex login and the posting service, when first needed). **Then
do not ask what they want to do.** ugckit sets up a recurring system of content that
promotes the user's app, so there is one path: go straight to `product` and walk the
slideshow path — the research of the niche, the strategy, the handles, the content plan.
With a niche or an app name and no app, `product` records the phrase and `apps` runs.
Tell them what the research will cost before you spend it.

The one exception: a user who says explicitly that they only want a quick test of
generating a video skips the research. Record it (`scripts/supagen.py intent
quick-test`), finish setup without Monid, and run `supagen-setup`, then the recreation
path. A reference video by itself is not that request.
