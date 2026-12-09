---
name: setup
description: One-time setup — the app comes first. The first thing you ask is the user's app (the repo, the App Store link or the website); in the same turn you check the tools and the brain and start the Atlas server in the background. As soon as the app's name is known, you make the app's workspace and open the Atlas on that app's canvas (/app/<slug>/canvas), in the same turn, then read the app. The Monid key is not part of setup — it is asked for just in time, before the research first spends (§ 4). Short on purpose; Supagen (video generation) is not part of it. Run this before any other stage.
---

# Stage 0 — setup

Runs once per machine + workspace, not once per project. Do not proceed to any other
stage until `scripts/state.py` reports setup done.

**Setup is short, it offers one path, and the app comes first.** ugckit sets up a
recurring system of content that promotes the user's app: the research of the niche,
then a strategy, then the handles, then the content plan. So the first question is
about the app, not about a key: the one whose repo they can share and connect, or its
App Store link, or its website. Setup checks only what the first steps need (the tools,
the brain, Node for the Atlas) and goes straight on to that app. **Do not ask the user
what they want to do**: there is no fork here. A reference video the user brings is not
a separate path either: it waits for the plan, where it becomes a video row that
recreates it (`Recreate`, the `plan` skill).

**The Atlas opens on the app's own canvas, as soon as the app's name is known.** In
the first turn, start the Organic Factory UI in the background, so it is ready, but do
not open it: there is no blank canvas before an app exists. When the user's answer
names the app, make its workspace and open its canvas in the same turn:
`/app/<slug>/canvas`, the page "The canvas", with the eight phases as cards, one under
the other (1 Setup, 2 The app, 3 Competitor apps, and on to production). Do not open
`/app/<slug>`, the home base: that page is for the daily work after onboarding. Then
read the app. The user keeps the page open
and watches each phase fill in as the work goes on.

**The Monid key comes later.** Nothing in setup or in phase 2 (the app) spends money.
The key is asked for only when the research first needs to spend through it (§ 4),
and the canvas shows phase 3 waiting on it until then. Do not ask for it in setup.

**Supagen is not part of setup.** It is needed only to generate video. The
`supagen-setup` skill brings it in just in time: when the reference of a recreation idea
is first read (`reference-read`, its watching layer), or after a video in the content plan
is locked (`video-lock`), before the first generation. Do not mention Supagen here, do not
ask for its key, and do not connect its MCP server.

**The one exception: a quick generation test.** If the user says explicitly that they
only want a quick test of generating a video, and no research, record it and skip
straight to `supagen-setup`, which takes them to generation:

    scripts/supagen.py intent quick-test

Then run step 1's checks (the app question does not apply; Node is not required for the
test), then `scripts/state.py set - setup done`, then the `supagen-setup` skill. Never
infer this from a video file or a vague wish; only the user's explicit words count.

## 0. After an update: migrate, once

Skip this on a fresh install (no `research/` project folders yet). On the first session
after `install.sh` ran over an existing folder, check every path that moved between the
old layout and this one. One moved:

| Old (kept in place) | New | How |
|---|---|---|
| `research/<project>/PRODUCT.md` | `apps/<slug>/APP.md`, `product.json`, `icon.jpg` | read the old file; `<slug>` is the project name lowercased (the `product` skill's rule); write `APP.md` in the `product` skill's shape (the head lines, then its six sections from the old file's six headings: "What it does" → "What it is", the niche and the search words into the head line and § Market and language, the gaps kept); the hero-features table is written from what the old file says, blank last column; then `scripts/product-facts.sh <slug> --id <id>` when the old file names an App Store id (that writes `icon.jpg` too), else `--typed "<name>" "<subtitle>"`, which records the source as typed and says the icon is missing: the user uploads it on the app page |

Checked and unchanged, so nothing to do: `research/<project>/<app>/…` (the ledger,
`NETWORK.md`, `TEARDOWN.md`, the handle folders), `research/<project>/searches/`,
`research/<project>/NOTES.md`, `pipeline/` (every stage folder, `state/pipeline.json`,
`feedback.jsonl`), `.env` and `.mcp.json`. New folders the installer made:
`brain/` (read-only), `apps/README.md`, `.agents/skills`.

Do it for every `research/<project>/PRODUCT.md` whose `apps/<slug>/APP.md` does not
exist yet. The old file stays where it is; nothing under `research/`, `pipeline/` or
`.env` is touched. Then say, in one line per project, what was read and what was
written. A user with no `PRODUCT.md` is told "nothing to migrate" and setup goes on.

From 0.3.1 on, `./ugckit update` fetches the kit and runs the installer; nothing moved
between 0.3.0 and 0.3.1, so the table above has nothing new to do.

**0.4.0 (Instagram) moves nothing either.** Every file written before reads as TikTok
only: a `HANDLE.md` without `## Accounts` is one TikTok account, a log line without
`data.platform` is TikTok's, and the old `posting-accounts.json` (one account per
handle) is still read; the next `posting-accounts.mjs` run writes it per platform. Say
in one line: "Instagram is available: an identity can repost there. To add it, run the
`handles` skill, step 1, for that identity (it writes the `## Accounts` table), then the
`posting-provider` skill (connect the account in Post Bridge, run posting-accounts.mjs).
From then on its decks are 10 slides or fewer." Do not add Instagram unasked.

**0.5.0: the recreation path is a planned video, in the Atlas.** The recreation stages
1–9, their skills (`ingest`, `watch`, `transcribe`, `breakdown`, `script`, `originate`,
`generate`, `review`, `composite`, `deliver`), their scripts and the review UI (`ugckit
ui`) are gone; the installer removed them. A video that recreates a post is now a video
row of `PLAN.md` with `Recreate` (the `plan` skill): `reference-read`, then video planning,
then the character pipeline, every step on the post's page in the Atlas. Nothing of the
user's moved: `pipeline/00-source` to `07-composite`, `pipeline/state/feedback.jsonl` and
the old stage values in `pipeline.json` stay where they are. Run

    python3 scripts/reference/reading.py legacy

It lists each old project (what it holds and what it can become) and the open notes of
`feedback.jsonl`. Say them in one line each, then offer, per project and only on the
user's yes: a reference or a transcript → read it again as a recreation
(`scripts/reference/read.sh <slug> pipeline/00-source/<project>/reference.mp4`, after the
user adds a video row for it); a prompt → its words and shot times are notes for
`video-script`; an `insert.json` → its screen recording goes into the screen library
(`screens`); a composite whose `insert.json` names a studio post → attached to that post
(`scripts/reference/reading.py attach <project> <video_id>`: the studio shows it as a video
made outside the pipeline; nothing is approved, the original stays); a composite with no
studio post or a plate → listed for the user, nothing made. Nothing is deleted. `scripts/state.py show`
prints the old stage values read-only. A `PLAN.md` row that names `originate` shows in the
studio as a planned video with a warning: plan it with `video-plan` when the user wants
it. A user with none of these is told "nothing to migrate".

A managed file the user had changed (an `atlas/` tweak, a reworded skill, a feature
only their app has) is merged, not replaced. The installer's summary lists three kinds:

- **kept as they are**: the new version does not change the file. Nothing to do.
- **merged**: the kit's changes are in the user's file and the user's changes stayed.
  The copy from before the merge is in `.ugckit-backup/<old version>/<path>`. Nothing to
  do, unless something the user relies on stops working; then compare with that copy.
- **could not be merged**: the user's file is untouched and the kit's version sits
  beside it as `<path>.ugckit-new`. Find these with
  `find . -name '*.ugckit-new' -not -path './node_modules/*'`. For each one, show the
  user in plain words what the kit changed and what they had changed, merge the two
  into `<path>` keeping both where they can live together, ask when they cannot, check
  the result (`node --check` for a script, `npm run build` in `atlas/` for the UI), and
  then delete the `.ugckit-new` file. The next update merges from the kit's new version.

A folder upgraded from 0.2 or older (no `.ugckit-manifest` before) had a changed file
backed up to `.ugckit-backup/<old version>/` and replaced. Say once where it is; do not
merge it back unless asked.

**Supagen, for a workspace set up before it left setup.** Run `scripts/supagen.py
status`. A workspace with setup done and a `SUPAGEN_API_KEY` in `.env` is recorded as
Supagen done (intent `existing`), with the templates the old setup created
(`video-watching-layer`, `ugc-recreation` at the recorded model, `ugc-character` when its
model is recorded). Its `.mcp.json` and `.cursor/mcp.json` are kept, and so are the
templates: `ugc-recreation` is now the text route of the character pipeline. Nothing to
ask; say in one line that video generation keeps working, from planned videos.

## 1. The first turn: the app question, the checks, the Atlas server

**Your first message asks about the app, before any command.** In one or two lines:

> Which app are we growing? Give me the one you can share: the path to its repository
> on this machine, or its App Store link, or its website. Any of the three works; more
> is better.

Then, **in the same turn, without waiting for the answer**, do the three things below,
and end the turn with the question again in one line. The question is the first thing
the user is asked; nothing else is asked before it.

**a. The checks.**

    scripts/doctor.py

Fix everything it marks with a red ✗. Common cases:

- **Node missing or older than 22.18** → red, because the Atlas server starts now:
  https://nodejs.org, or `brew install node`. One command, then wait.
- **ffmpeg missing** → `brew install ffmpeg` (macOS) or `apt install ffmpeg`.
- **python deps missing** → `.venv/bin/pip install -r requirements.txt`. (The video packages,
  `requirements-video.txt`, are not part of setup: `supagen-setup` installs them.)

A red item does not hold back the app question: ask it first, then give the one fix.
The Monid key and the `monid` CLI are information lines here ("asked for before the
research first spends, not now"). Leave them: § 4.

The brain (`brain/learnings-slideshows.md`, `SLIDESHOW-ANATOMY.md`,
`ACCOUNT-ARCHITECTURE.md` and the video files) is red when missing: an older kit
installed this workspace, so re-run `install.sh`.

**b. The Atlas server, not the page yet.** Start it in the background (it keeps
running):

    scripts/atlas.sh

The first start builds for about 20 seconds; with no `atlas/node_modules`, it installs
first, a minute or two. Do not open a page now and do not give a URL: the Atlas opens
on the app's own canvas as soon as the app's name is known (§ 2). If Node is missing,
the Atlas waits for it; start it right after the fix.

**c. Record setup as done.**

    scripts/state.py set - setup done

**Which agent is reading this.** Claude Code found this file in `.claude/skills/`;
Codex found it through `.agents/skills`, the link `install.sh` makes to the same folder
(`doctor.py` prints its state under "codex"). Tested 2026-09-18 on codex-cli 0.154.0:
without the link Codex lists none of the kit's skills; with it, `codex exec "take me
through setup"` picked this skill by name, read `AGENTS.md` for the rules, ran the
preflight and stopped where told. If the link is missing, the one command is
`mkdir -p .agents && ln -s ../.claude/skills .agents/skills`, then restart Codex.

**Four things are not checked here, on purpose.** The Monid key (the research), the
Codex login (the pictures), the posting service (Post Bridge or another scheduler) and
Supagen (video generation) are connected the first time they are needed: § 4 of this
skill, the first picture the kit makes (today `persona-identity`), and the
`posting-provider` and `supagen-setup` skills. `doctor.py`
prints their state as information only. Do not ask for any of them now; say once that
"the keys and logins come later, each when we first need it, and I say so first".

## 2. The app: the workspace and the Atlas first, in the same turn

When the user answers, do these three things in one turn, in this order:

1. **Decide the slug from the app's name** (the `product` skill, § The slug). The name
   is usually in what they gave: the App Store link's path
   (`apps.apple.com/us/app/<name>/id…`), the website's title or domain, the repository's
   folder or package name. If it is not clear, use the name they wrote; `product` can
   correct the display name later, the slug stays.
2. **Make the app's workspace and open the Atlas on its canvas:**

        mkdir -p apps/<slug>
        scripts/state.py init <slug>

   Then open `http://localhost:3210/app/<slug>/canvas` for the user (`open` on macOS,
   `xdg-open` on Linux, or the agent's own browser pane when it has one) and give the
   URL as well. If the server is not serving yet, wait for its "serving" line first.
   Say in one sentence why: "This is where you watch the work: each phase fills in as
   we go." Phase 1 shows done, and phase 2, The app, is in progress.
3. **Start phase 2, reading the app:** the `product` skill (phase 2 of the slideshow
   path, `AGENTS.md` § The slideshow path). It is free: an App Store lookup, a website
   fetch or a read of the repo. The canvas fills as `APP.md`, `product.json` and
   `icon.jpg` land. If they have only a niche or an app name, `product` records the
   phrase; the app itself is read when they have one.

## 3. Then the research

After the user confirms the niche phrase and the search words, phase 3 (Competitor
apps) starts with the `apps` skill. Its first keyword round is the first search and the
first spend, so the Monid step comes right before it (the `apps` skill, § The Monid
step, with § 4 below for the key): in plain words, what Monid searches, what it costs,
and that it is spent only with the user's yes on a cap; then `./ugckit key`. No search
starts before that. Say that nothing costs money until then, and that you will say the
figure first. While round 1 runs, the `apps` skill asks the user which competitor apps
they already know; those go into the ledger and into the next rounds' keywords. The
Atlas stays on the app's canvas for the whole competitor search: the phase 3 card,
Competitor apps, fills one of its five slots per app found. The user confirms the app list in chat before the
promoter search starts.

## 4. The Monid key — just in time, before the first spend

**When.** Before the first command that spends through Monid, and not earlier: in the
slideshow path that is phase 3, the first `apps.sh` round. If another Monid script runs
first (`network.sh`, `harvest.sh`, `niche-search.sh`, `niche-import.sh`,
`niche-fetch.sh`, `hashtag-pool.sh`, the sync's Monid fallback), the step comes before
it. A script run without the key stops before any call and points here. Check first:

    scripts/doctor.py --monid

No red ✗ means the key and the CLI are in place: go on. Otherwise, in the same message
as the figure of the first round, first say in plain words how Monid is used: it searches
TikTok for the keywords (`<niche> app` and the like) and returns the top posts with their
accounts, captions, hashtags and views; it usually costs 1-2 cents a keyword, at most
about $0.074 (the posts of the last six months and of the last month, and up to 500
slideshows of the last twelve months), a few tens of cents a round at the most; and it is spent only with the user's yes on a cap, which
the scripts cannot pass. Then: "It needs your Monid key, once." Then the steps below.

**The CLI.** `monid` missing → `npm install -g @monid-ai/cli` (Node is in place since
step 1). Monid publishes its own agent instructions at https://monid.ai/SKILL.md —
`./ugckit key` is their "keys add" step done safely; the optional `monid setup --client
<your-agent-name> --email <their email>` signal you may run if they agree.

**The key.** One secret ends up in `.env`: `MONID_API_KEY`. The command also registers
the key with the monid CLI, which keeps its own store and ignores `.env`; `doctor.py`
checks both places. There is one command, and it takes no arguments:

    ./ugckit key

It asks for the value and hides what the user types. **Give them exactly that, character
for character.** Do not write `./ugckit key MONID_API_KEY` — a name after `key` reads
like a blank to fill in, and what people fill it in with is the secret itself, which
then sits in their shell history.

**Do not tell them to "edit .env" or "open the file".** Many users are not in an editor
and will not know how.

**You cannot run this yourself, and must not try.** It exits non-zero when its input is
not a terminal, because for you to pipe a value in, the value has to be in your context
first — which is the thing being avoided. So:

1. Tell them where the value is: https://app.monid.ai/access/api-keys (an account at
   app.monid.ai first). They also need credit there; a few dollars covers many teardowns.
2. Give them `./ugckit key`. In Claude Code they can put `!` in front of it to run it
   inside the session.
3. **Wait.** Do not move on until they say they are done.
4. Verify with `scripts/doctor.py --monid` — never by reading `.env`. The Monid key is
   accepted and the balance is above zero.

Then the round runs, after the user's yes on its figure or on the R1 cap (rule 9). In
phase 3 the `apps` skill then asks, while round 1 runs, which rival apps the user
already knows.

Besides hiding the value, the command fixes the three things that silently break a
hand-edited `.env`: a missing trailing newline welding two variables into one, and the
quotes or trailing space people copy along with the key. All three show up later as a
401 with nothing pointing at the cause.

**Never ask them to paste the key into the chat, and never print it.** If you must
inspect `.env`, redact:

    sed -E 's/((sk_|monid_)[A-Za-z0-9]{6})[A-Za-z0-9_-]*/\1***REDACTED***/g' .env
