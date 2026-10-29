# ugckit

Give it a reference video. Get back your own version of it — same structure, your script,
your character, optionally with a real app demo playing on a phone in the shot.

Or give it your product, a niche or an app name. It works out the niche, finds up to five
apps in it that promote on TikTok, finds who really promotes each one, pulls their content,
transcribes the on-screen hook off every post, and writes one teardown per app. The
best-performing post becomes the reference for the recreation pipeline, or the teardowns
become the brief for a script written from scratch. Niche in, finished video out.

Or give it an app to grow. It researches the niche's slideshows, designs the accounts,
builds one handle at a time, plans two posts a day per handle, and then, post by post,
writes the deck, makes the pictures on your Codex plan, composites the slides and sends
them to your posting service. Every week it reads the numbers back into the plan. App in,
two slideshows a day per handle out.

It is an agent, a set of skills, the scripts they drive, and a local review UI. You talk
to the agent; it runs the pipeline.

## The easiest way in

Open any coding agent — Claude Code, Cursor, Codex — and paste this. It installs
everything and walks you through the rest, one step at a time.

```
Set up ugckit for me in a new folder called organic-factory, then take me through setup.

1. Run exactly this in the terminal:
   curl -fsSL https://raw.githubusercontent.com/suparahul/ugckit/main/install.sh | sh -s -- organic-factory

2. Go into the organic-factory folder, read AGENTS.md, and follow it.

3. The stage instructions are plain markdown files, one per stage, under
   .claude/skills/<stage>/SKILL.md. Any agent can read them; the folder name
   is only where Claude Code looks. Read the setup one and do everything it
   says, in order. When it is done, go straight on to my app: setup says how.

How to treat me while you do this:
- Assume I have never used a terminal. Give me ONE command at a time, written out
  exactly as I should type it, and wait until I say it worked.
- Never ask me to paste my API key into this chat.
- When I have to click something in a browser or a settings menu, tell me exactly
  where to click.
- Tell me before anything costs money, and how much.
```

That is all a first-time user needs. Everything below is the manual version.

Claude Code and Codex both work. The skills are one set of files under `.claude/skills/`;
the installer links `.agents/skills` to it, which is where Codex looks (tested on
codex-cli 0.154: Codex found and followed the `setup` skill through the link, and saw
none of them without it). Both agents read `AGENTS.md` at the project root.

## Install

One line, nothing to clone:

    curl -fsSL https://raw.githubusercontent.com/suparahul/ugckit/main/install.sh | sh -s -- organic-factory

Or from a clone:

    git clone https://github.com/suparahul/ugckit && cd ugckit
    ./install.sh ~/organic-factory

The installer checks for ffmpeg, python 3.9+, curl and git, scaffolds the project,
creates a `.venv` with the light dependencies and installs the Atlas packages, so the
first look at the research does not wait for them. The large video packages
(`requirements-video.txt`: faster-whisper, opencv) come later, when a video needs them. It is
idempotent — re-running upgrades the scripts and skills and never touches your `.env`,
your prompts, or anything you have generated. Used it before? Do not start a new folder:
see [Upgrading](#upgrading) below.

## Upgrading

Go into your folder and run the update command:

    cd organic-factory
    ./ugckit update

A folder installed before 0.3.1 has no `update` command yet. Run the install command
with no argument once; from then on `./ugckit update` works:

    cd organic-factory
    curl -fsSL https://raw.githubusercontent.com/suparahul/ugckit/main/install.sh | sh

No new folder, no data move. (If you pass the folder name while already inside the
folder, the installer notices that the folder is a ugckit install and upgrades it in
place, instead of making `organic-factory/organic-factory`. If an earlier run left
such an empty nested copy, the installer names it so you can remove it; it does not
remove anything itself.)

Then open your agent in the same folder and paste this:

```
I have upgraded ugckit in this folder. Take me through the update.

1. Read AGENTS.md.

2. The stage instructions are plain markdown files under .claude/skills/<stage>/SKILL.md.
   Read the setup one and do only its migrate step, "After an update: migrate, once".
   Tell me what moved and what stayed where it was.

3. Then tell me where my work is: which app, which handles, and which phase of the
   pipeline is next. Stop there and ask me before anything that costs money.

How to treat me while you do this:
- Assume I have never used a terminal. Give me ONE command at a time, written out
  exactly as I should type it, and wait until I say it worked.
- Never ask me to paste my API key into this chat.
- When I have to click something in a browser or a settings menu, tell me exactly
  where to click.
- Tell me before anything costs money, and how much.
```

**Replaced:** the scripts, the skills, `AGENTS.md`, `CLAUDE.md`, `ugckit`, `docs/`,
`atlas/` and `brain/` — the code and the instructions. **Kept:** `.env`, `.mcp.json`,
`research/`, `pipeline/`, `apps/`, `.venv`, your prompts and everything you generated.
A managed file you had changed by hand (a tweak in `atlas/`, a reworded skill, a
feature only your app has) is **not** replaced. It is copied to
`.ugckit-backup/<old version>/<same path>`, and then the kit's changes since your last
install are merged into it, so your changes stay and the kit's arrive. When the new
version does not change that file, it stays exactly as it is. When your change and the
kit's change touch the same lines, your file stays as it is and the kit's version is
written beside it as `<file>.ugckit-new`; the agent merges the two with you (the
`setup` skill, § 0). The installer's summary lists every file it kept, merged or left
with a `.ugckit-new`. A new file you added (one the kit never shipped) is never
touched. (A folder installed before the kit kept a manifest of what it shipped, 0.2 and
older, still gets the old behaviour once: the changed file is backed up and replaced.) On the next session the agent offers
the migrate step of the `setup` skill: it reads the files whose place moved
(`research/<project>/PRODUCT.md` → `apps/<slug>/APP.md` plus the callout facts),
writes the new ones, and leaves the old ones in place.

## Then

    cd ~/organic-factory
    ./ugckit key                        # asks for your Monid key, the one secret setup needs
    ./ugckit doctor                     # tools, deps, the Monid key and balance
    claude                              # or: codex — both read AGENTS.md and the same skills

Ask the agent to run the **setup** skill first. It checks the tools and the Monid key,
then goes straight to your app: the competitor apps, how each is promoted, the Atlas,
then the strategy, the handles and the content plan. There is no choice of path to make.

### Video generation (optional)

Setup never asks for Supagen. It is needed only to generate video, and the agent brings
it in just in time, with the `supagen-setup` skill: after a video in your content plan is
locked (`video-lock`), before the first generation. `video-fit` tells you this when your
plan first asks for a video. The one other way in is to say you only want a quick test
of generating a video; then setup skips the research and goes to `supagen-setup`.

Supagen is reached two ways, and you need both:

- **MCP**, for the templates (`list_models`, `create_template`, `create_version`,
  `activate_version`): short calls. The server is `https://mcp.supagen.dev/mcp`,
  Streamable HTTP, OAuth 2.1. **There is no package to install and no token to paste.**
- **curl**, for generation, with `SUPAGEN_API_KEY`: a render runs for minutes and MCP
  calls abort at 60 seconds.

What `supagen-setup` does, in order:

1. `scripts/supagen.py mcp` writes the server into `.mcp.json` (Claude Code) and
   `.cursor/mcp.json` (Cursor). Restart the agent once. Then approve in the browser:
   Claude Code `/mcp`, select supagen, Authenticate; Cursor approves on first use.
   **Codex**: add `[mcp_servers.supagen]` with `url = "https://mcp.supagen.dev/mcp"` to
   `~/.codex/config.toml` (check `codex mcp --help` first; a stdio-only version bridges
   it with `command = "npx"`, `args = ["-y", "mcp-remote", "https://mcp.supagen.dev/mcp"]`).
   **Claude desktop and other apps with no project folder**: Settings → Connectors →
   Add custom connector → the URL → Connect. Any other client that speaks Streamable HTTP
   takes the same URL.
2. The agent calls `ping` and `list_workspaces` (the only real proof that the login
   happened) and writes the workspace id with `./ugckit workspace <id>`.
3. You run `./ugckit key supagen`. It hides what you type; never paste the key in chat.
4. The agent creates only the templates the locked plan needs (`scripts/supagen.py need
   <video>`), activates each, and records it. `scripts/supagen.py check <video>` must pass
   before the first generation, so nothing in Supagen is missing or half set up.

A workspace set up before Supagen left setup (setup done and a Supagen key) is read as
Supagen done, with the templates the old setup made; its `.mcp.json` is kept.

## The pipeline

Two halves. The research half is the path setup starts; the recreation half runs a video
from your plan (or a quick generation test) once Supagen is set up.

| Stage | What happens | Cost |
|---|---|---|
| R0 product | read your website, doc or repo; write what the product is and which niche it is in | — |
| R1 apps | `<niche> app` searches in rounds, expanding the keywords from each confirmed app, until five apps are found; one yes for all rounds, with a cost cap | ~$0.04 a keyword |
| R2 network | per app, the handles that really promote it — with evidence, or rejected | ~$0.02 a search |
| R3 harvest | metrics, cover frames, and the on-screen hook off every cover; breadth first: the top three handles of every app, then the Atlas opens, then the rest | ~$0.02 an account |
| R4 deepen | per app, top 5 accounts by views, their best posts as video or slides | free — reuses R3 |
| R5 teardown | one thirteen-heading analysis per app, then hand the winner to stage 1 | — |

The unit of research is the app. A niche is a short phrase — `cat care`, `looksmaxxing`.

A full app teardown is a few cents of Monid. The expensive resources are turns and
attention, not API calls.

| Stage | What happens | Cost |
|---|---|---|
| 0 setup | verify environment and the Monid key (Supagen comes later: `supagen-setup`) | — |
| 1 ingest | trim the reference, measure cuts, contact sheets | free, local |
| 2 watch | Gemini describes the scene in six sections | ~$0.01 |
| 3 transcribe | local Whisper transcript + prosody numbers | free, local |
| 4 breakdown | reconcile all three into one spec | — |
| 5 script | write `prompt.txt` (+ `insert.json`) | — |
| 5 originate | *or* write it from research instead of from a video | — |
| 6 generate | make the video | $0.60 default |
| 7 review | measure cuts, green screen, dialogue, pitch | free, local |
| 8 composite | put a real app screen on the phone | free, local |
| 9 deliver | final check and handover | — |

Progress lives in `pipeline/state/pipeline.json`. The agent reads it before every action,
so you can stop and resume at any point. That matters most in the research half: a harvest
over twenty accounts runs for a long time, and every stage of it is resumable — an account
already scraped is not paid for twice, a cover already on disk is not fetched again.

## The slideshow path

The third route. An app in, two slideshows a day per handle out. Eight phases; each one
writes fixed files under `apps/<slug>/`, and the Organic Factory UI (`./ugckit atlas`,
http://localhost:3210/app/`<slug>`) reads them in place — a phase is "filled" when its
files exist, nothing is recorded. Ask the agent for the skill by name.

| # | Phase | Skill | What happens | Cost |
|---|---|---|---|---|
| 1 | setup | `setup` | environment, keys, the brain in place | — |
| 2 | the app | `product` | `APP.md`, `product.json` and the icon from the App Store, a repo or a website | — |
| 3 | competitor apps | `apps` → `teardown`, then `apps-learnings` | the R1–R5 research above, then its lessons written into the findings | ~$0.75 for five apps |
| 4 | the niche | `niche-search`, `niche-hunt`, `niche-fetch`, `niche-read` | search the niche's slideshows, scroll for the best by hand, pull one batch, read it | ~$0.03 search (~$0.09 with Instagram), ~$0.03 a batch |
| 5 | account architecture | `account-architecture` | how many handles, which role each plays, approved on the strategy page | — |
| 6 | handle identities | `handles`, `persona-identity` | one handle at a time: the identity, the reference pictures, the account on TikTok (and on Instagram, when it reposts there) | — |
| 7 | app fit and plan | `app-fit`, `plan` | where the app sits in the post, then two posts a day per handle as `PLAN.md` | $0.0015 a tag if measured |
| 8 | production | per post `deck`, `images`, `callout`, `render`, `post`; `posting-provider` once; `sync` daily; `read` weekly | the deck, the pictures, the app card, the slides, the send; the numbers back | Codex plan, posting subscription, sync under a cent a day |

The read order from phase 4 on is fixed: the brain (`brain/`, three files, read-only),
then the findings of this app (`apps/<slug>/niche/`), then the app. Every value the agent
proposes names its source.

The pictures are made by Codex on your Codex plan. If Codex is your agent it makes them
inline; if Claude is, it starts `codex exec` in the background and waits. The login is
checked at the first picture, the posting service (Post Bridge by default) is connected at
the first send — never earlier. The manual steps — the scroll, the account creation, the
bio — come as recipes with a tick box on the handle page.

**Instagram, as a repost.** An identity can also post on Instagram: the `handles` skill adds
the account (a professional account; its name may differ), and from then on every deck
of that identity goes to both platforms in one send, at the same time. Instagram is
always published directly, as 4:5 JPEG slides with the cover text burned in, the same
caption as TikTok and no music (add it in the Instagram app: Edit, then Replace Audio).
Its decks are 10 slides at most, because Instagram's API takes 10. Its numbers come from
Post Bridge, with no Monid call; its saves are not reported by any source. The research
stays TikTok only. Details: `docs/instagram.md` in your folder.

Progress is S1–S6 in `pipeline/state/pipeline.json` (`./ugckit state show <slug>`). A video the
niche read found worth recreating hands off to stage 1 of the recreation half; a plan row
of kind `video` is written by `originate` and joins production at `post`.

## Two screens

- **Organic Factory UI** (`./ugckit atlas`, http://localhost:3210) — the home base of each
  app, the studio, the post and handle pages, and the Atlas, its research part. The Atlas
  opens after the first harvest pass (one cluster per app: the first app comparison) and
  after each teardown.
- **Review UI** (`./ugckit ui`, http://127.0.0.1:7878) — the recreation half. Opens when a
  prompt exists, after every generation, and at delivery.

The agent starts both at the right moment and hands you the link.

## Three ways in

- **You have a reference video.** Stage 1 measures it, and stage 5 `script` writes the
  prompt from those measurements.
- **You have a product, a niche or an app name.** R0 works out the niche, R1 finds the
  apps, R2–R5 analyse how each one is promoted. Then either hand the best post to stage 1
  and carry on as above, or skip the reference half entirely and let stage 5 `originate`
  write the prompt from the teardowns and the hook library.

Both meet at stage 5, and stages 6–9 do not know or care which route was taken.
- **You have an app to grow.** The slideshow path above: eight phases, from the app to
  two posts a day per handle. It uses the research half as its phase 3 and the recreation
  half for the occasional video.

## Three flows

Selected by which files exist in `pipeline/05-prompt/<project>/`:

- `prompt.txt` — **simple**: text-to-video, done.
- `+ insert.json` — **complex**: generate a green-screen plate, then composite a real
  screen recording onto the phone, with the thumb correctly occluding it.
- `+ refs.json` — **referenced**: hand reference clips to the model. Rarely what you want;
  read rule 1 in `AGENTS.md` first.

## The Organic Factory UI, and the Atlas

    ./ugckit atlas     # http://localhost:3210

The whole interface is the Organic Factory UI; the Atlas is its research part. The Atlas
is everything the research half scraped, on one surface: an orb with one cluster per app, a
front door per app with its whole network in one carousel and the thirteen-heading
teardown, a dossier per account, a page per post with the video or the slides and the
verbatim hook, and threads that pull the same hook across every app you studied. It reads
`research/` in place and starts empty; every app you harvest appears on the next run.
The rest of the Organic Factory UI serves the slideshow path: one canvas per app at `/app/<slug>`,
one compartment per phase, the post page with the deck, the candidate pictures and the
approvals, and the handle page with the tick boxes. It reads `apps/` in place too.
Needs Node 22.18+, which nothing else in ugckit does. Lifted from the organic-social Atlas.

## The review UI

    ./ugckit ui        # http://127.0.0.1:7878

Projects on the left; assets, video player and the editable prompt on the right. The
feedback box appends to `pipeline/state/feedback.jsonl`, which the orchestrator reads at
every stage — so a note lands whether or not an agent is running. Binds to localhost
only and has no auth; do not expose it.

## Why the guardrails exist

`AGENTS.md` carries fourteen hard rules. Each cost real money or a wasted round trip to
learn, and the scripts enforce them rather than trusting anyone to remember:

- **Text-to-video is the default.** Reference-to-video cannot reproduce text — app UI
  comes back as a pastiche with nonsense strings. `generate.sh` refuses to switch modes
  without an explicit `ALLOW_REFS=1`.
- **The active version is the model that runs.** The REST invoke endpoint ignores
  `version_number` — tested — so switching model is `activate_version` plus
  `state.py model set`, and the scripts read the local record for cost and caps.
- **Generation goes over curl, never MCP** — MCP tool calls abort at 60s and generation
  takes minutes.
- **The prompt cap is 5000 characters, not bytes.** Em dashes are 3 bytes each, so a
  byte-counting check rejects valid prompts. Both `generate.sh` and the UI count
  characters.
- **`generate.sh` will not spend money without `CONFIRM=1`**, and prints the computed
  cost first. Reported costs have been observed wrong by 2× in both directions.
- **Duration goes in `extensions`**, because every fal model serialises an integer
  duration as `"20s"` and then rejects its own string.
- **The prompt is sent exactly once.** Supagen concatenates `system_instructions` with
  message content rather than choosing, so the templates are messages-only.

Five of the fourteen are about the research half, and they share a shape: the failure
looks like success and the run carries on.

- **A photo post is not a video**, and TikTok hands you a `video.url` for it anyway —
  what is behind it is the sound. The slides are in `posts.json`, in the `images` array.
  In the reference corpus the single biggest post, at 41.8M views, is a photo post.
- **Never yt-dlp a link Monid already returned**; it re-solves the page, fails, and leaves
  every folder created and empty.
- **Every URL in `posts.json` expires**, so covers, slides and videos are pulled in the
  same session as the metrics.
- **One Monid call at a time.** Concurrent calls return HTML error pages that look exactly
  like running out of credit. `monid.sh` takes a lock and checks the response is JSON.
- **Never trust an extension or a non-empty folder.** Every download is ffprobed for a real
  video stream and deleted if it has none.

## Models

One template, one version per model. Switch with `activate_version` + `state.py model set`.

| Model | Max length | Price | A full run |
|---|---|---|---|
| **MiniMax H3 Max** (default) | 15s | $0.04/s | **$0.60** |
| Wan 3 Prime | 30s | $0.14/s | $2.80 at 20s |
| Gemini Omni Flash 1.1 | 10s | $0.10/s | $1.00 |

Length forces the choice. MiniMax unless you need more than 15 seconds.

## Requirements

ffmpeg · python 3.9+ · curl · git · [monid](https://monid.ai) (`npm install -g @monid-ai/cli`) ·
Node 22.18+ for the Atlas · a Monid key with a few dollars of credit · Claude Code or Codex
(Codex logged in for the pictures) · a Post Bridge key for the posting · for video
generation only, a Supagen account and workspace

## Layout

    AGENTS.md              the orchestrator contract — read this first
    CLAUDE.md              pointer to AGENTS.md
    ugckit                 command dispatcher
    .claude/skills/        one skill per stage
    scripts/               the tools the skills drive
      monid.sh             shared research plumbing — where rules 10-14 are enforced
      apps.sh network.sh   R1 and R2: find the apps, then who promotes each one
      library.py           query the hook library rather than reading it
      templates.json       desired Supagen workspace state + known model limits
      supagen.py           Supagen just in time: the record, the templates a plan needs, the MCP config
      prompts/             system instructions for the watching layer
      ui/                  the local review UI
    requirements.txt       the light Python packages install.sh installs
    requirements-video.txt the large video packages, installed just in time
    docs/                  annotated insert.json example
    atlas/                 the research browser — `ugckit atlas`, Node 18+
    research/              what the research phase found: <project>/<app>/<handle>/
    pipeline/              your work, stage by stage
    brain/                 the slideshow lessons, read-only, shipped with the kit
    apps/                  the slideshow path, one folder per app: niche, strategy,
                           handles, production — see apps/README.md
