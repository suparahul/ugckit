# ugckit

Give it your product, a niche or an app name. It works out the niche, finds up to five
apps in it that promote on TikTok, finds who really promotes each one, pulls their content,
transcribes the on-screen hook off every post, and writes one teardown per app.

Then give it an app to grow. It researches the niche's slideshows, designs the accounts,
builds one handle at a time, plans two posts a day per handle, and then, post by post,
writes the deck, makes the pictures on your Codex plan, composites the slides and sends
them to your posting service. Every week it reads the numbers back into the plan. App in,
two slideshows a day per handle out.

Videos are ideas of the same plan. Each one is planned from the video anatomy (a hook job,
a beat recipe, the handle's character) and made by the character pipeline, gate by gate.
An idea can recreate a video you found: give the plan row the post and `Recreate`, and the
kit reads it (its cuts, its words, its pace, its hook and recipe), then makes your own
version of it — same structure, your script, your character, optionally with your real app
on a phone in the shot.

It is an agent, a set of skills, the scripts they drive, and a local UI, the Atlas. You
talk to the agent; it runs the pipeline; you see and approve every step in the Atlas.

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

The key moments. Do not skip any of them:
- Ask me for my app first, before anything else.
- As soon as you know my app's name, make its workspace and open the Atlas on
  my app's canvas (/app/<slug>/canvas). Keep that page open: it follows each step.
- Explain Monid and get my yes on its spending cap just before the first
  search, never earlier.
- Run long searches in the background and keep talking to me while they run.
- Get my yes on the list of competitor apps before you search for their promoters.
- At each step, send the Atlas to the page that shows that step.

How to treat me while you do this:
- Assume I have never used a terminal. Give me ONE command at a time, written out
  exactly as I should type it, and wait until I say it worked.
- Never ask me to paste my API key into this chat.
- When I have to click something in a browser or a settings menu, tell me exactly
  where to click.
- Ask me before anything costs money, and tell me the figure.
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
Atlas, whose server setup starts in its first turn, does not wait for them. The large video packages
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
    claude                              # or: codex — both read AGENTS.md and the same skills

Ask the agent to run the **setup** skill first. The app comes first: its first question
is about your app (the repository you can share, the App Store link or the website). In
the same turn it checks the tools. As soon as you name your app, it opens the Organic
Factory UI in your browser on that app's canvas, the eight phase cards from Setup to
Production, so you watch each one fill in. Then it reads your app, finds the competitor apps and how each is promoted, then the strategy,
the handles and the content plan. There is no choice of path to make.

No key is asked for in setup. The Monid key comes right before the first competitor
search. The agent first says in plain words how Monid is used: it searches TikTok for
keywords like `<niche> app`, it costs at most about 44 cents a round, and it is spent only after
your yes on a cap. Then it gives you `./ugckit key`, which asks for the key and hides
what you type. No search starts before that. While the first search runs, the agent asks
which competitor apps you already know; it adds them to the search.

### Video (optional)

Setup never asks for Supagen. It is needed only for video, and the agent brings it in just
in time, with the `supagen-setup` skill: when a video idea's reference is first read (its
watching layer), or after a video in your content plan is locked (`video-lock`), before the
first generation. `video-fit` tells you this when your plan first asks for a video. The one
other way in is to say you only want a quick test of generating a video; then setup skips
the research and goes to `supagen-setup`.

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
4. The agent creates only the templates the moment needs (`scripts/supagen.py need
   <video>`, or `need --reading` for a reference's read), activates each, and records it.
   `scripts/supagen.py check <video>` must pass before the first generation, so nothing in
   Supagen is missing or half set up.

A workspace set up before Supagen left setup (setup done and a Supagen key) is read as
Supagen done, with the templates the old setup made; its `.mcp.json` is kept.

## The pipeline

The research is the path setup starts. Its stages:

| Stage | What happens | Cost |
|---|---|---|
| R0 product | read your website, doc or repo; write what the product is and which niche it is in | — |
| R1 apps | the Monid step first (how it is used, the cost, your yes on a cap, the key); then `<niche> app` searches in rounds (each keyword: posts of the last six months and of the last month, and slideshows of the last twelve months; R2 and the niche search keep slideshows of the same twelve months), expanding the keywords from each confirmed app and from the rivals you name while round 1 runs, until five apps are found | ~$0.04 a keyword |
| R2 network | per app, the handles that really promote it — with evidence, or rejected | ~$0.02 a search |
| R3 harvest | every confirmed creator in one run: the 10 most popular posts, and below the bar (10k views or 100 likes) it stops there; above it the 10 latest too, the covers, the promotional posts and their video or slides | ~$0.01 a creator |
| R4 teardown | per app, the top promotional posts across all its creators read frame by frame (or slide by slide) with their verbatim hooks — you may name creators to include — then one thirteen-heading analysis and the best video post worth recreating | free — reads what R3 downloaded |

The unit of research is the app. A niche is a short phrase — `cat care`, `looksmaxxing`.

A full app teardown is a few cents of Monid. The expensive resources are turns and
attention, not API calls.

A video of your plan goes through these steps. Each one shows on the post's page in the
Atlas, and each gate is your click there:

| Step | What happens | Cost |
|---|---|---|
| reference-read (a recreation only) | trim the reference, measure its cuts, contact sheets, Gemini's six-section report, local Whisper transcript and pace, the breakdown, its hook job and recipe | ~$0.01 (the report), the rest free |
| video-fit, video-plan, video-script | the anatomy, the brief, the script with every word, beat and time | — |
| video-lock | your approval of the plan | — |
| character-shots | the shots, the keyframes, the prompts; gate A, the storyboard and its cost | — |
| character-generate | one segment per run, after your yes to its computed cost | from $0.20 a 5 s segment |
| character-review | measure the take (cuts, green screen, dialogue, pitch, identity); gate B | free, local |
| character-composite | put the real app screen on the phone | free, local |
| character-assemble, character-deliver | one file, captions and overlays; gate C; the honest summary | free, local |

Progress lives in `pipeline/state/pipeline.json`. The agent reads it before every action,
so you can stop and resume at any point. That matters most in the research: a harvest
over twenty creators runs for a long time, and every stage of it is resumable — a creator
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
| 3 | competitor apps | `apps` → `teardown`, then `apps-learnings` | the R1–R4 research above, then its lessons written into the findings | ~$1.50 at the most for five apps |
| 4 | the niche | `niche-search`, `niche-hunt`, `niche-fetch`, `niche-read` | search the niche's slideshows, scroll for the best by hand, pull one batch, read it | first search under a cent, then ~$0.03 a full search, ~$0.03 a batch |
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

Progress is S1–S6 in `pipeline/state/pipeline.json` (`./ugckit state show <slug>`). A plan row
of kind `video` is planned (`video-plan`) and made by the character pipeline, then sent like
a slideshow (`post`). A video the niche read or a teardown found worth recreating becomes
such a row, with the post as its `Source` and `Recreate` filled.

## The screen

**The Organic Factory UI** (`./ugckit atlas`, http://localhost:3210): the home base of each
app, the studio, the post and handle pages, and the Atlas, its research part. It opens as
soon as you name your app, on that app's canvas, and stays open: each phase fills in
there as the work goes on. It is live: while the competitor apps are found, the phase 3
card on the canvas fills one slot per app; while their promoters are found, the Atlas page lists
every creator found, with a link to each TikTok profile; posts show in All Posts from the
harvest on, as each creator is pulled; and each app fills in after its teardown. A video post's page shows every step of the video, from a
recreation's reference to the delivered file, and every approval is your click there. The
agent starts it at the right moment and hands you the link.

## Ways in

- **You have a product, a niche or an app name.** R0 works out the niche, R1 finds the
  apps, R2–R4 analyse how each one is promoted.
- **You have an app to grow.** The slideshow path above: eight phases, from the app to
  two posts a day per handle, with the research as its phase 3, and videos as ideas of the
  same plan.
- **You found a video you want your own version of.** It becomes an idea of the plan: a
  video row with the post in `Source` and `Recreate` = `close` (the timing copied) or
  `structure` (the structure only). The kit reads it (`reference-read`), plans it from that
  reading and makes it with your handle's character and your real app.

## The Organic Factory UI, and the Atlas

    ./ugckit atlas     # http://localhost:3210

The whole interface is the Organic Factory UI; the Atlas is its research part. The Atlas
is everything the research half scraped, on one surface: an orb with one cluster per app, a
front door per app with its whole network in one carousel and the thirteen-heading
teardown, a dossier per account, a page per post with the video or the slides and the
verbatim hook, and threads that pull the same hook across every app you studied. It reads
`research/` in place and starts empty; every app you harvest appears on the next run.
The rest of the Organic Factory UI serves the slideshow path: the home base of each app at `/app/<slug>`,
the canvas at `/app/<slug>/canvas` with one card per phase, the post page with the deck, the candidate pictures and the
approvals, and the handle page with the tick boxes. It reads `apps/` in place too.
Needs Node 22.18+, which nothing else in ugckit does. Lifted from the organic-social Atlas.

## Why the guardrails exist

`AGENTS.md` carries fourteen hard rules. Each cost real money or a wasted round trip to
learn, and the scripts enforce them rather than trusting anyone to remember:

- **No video model makes the app, and research footage is never an input.** Reference
  conditioning cannot reproduce text — app UI comes back as a pastiche with nonsense
  strings. The real app goes on a green phone and is composited, or is laid in at
  assembly. `generate.sh` refuses an app screen as a reference, and research footage
  everywhere but a reaction's motion copy.
- **The active version is the model that runs.** The REST invoke endpoint ignores
  `version_number` — tested — so switching model is `activate_version` plus
  `scripts/character/state.py model set`, and the scripts read the local record for cost
  and caps.
- **Generation goes over curl, never MCP** — MCP tool calls abort at 60s and generation
  takes minutes.
- **The prompt cap is 5000 characters, not bytes.** Em dashes are 3 bytes each, so a
  byte-counting check rejects valid prompts. `generate.sh` and the prompt lint count
  characters.
- **`generate.sh` will not spend money without `CONFIRM=1`**, and prints the computed
  cost first. Reported costs have been observed wrong by 2× in both directions.
- **Duration goes in `extensions`**, because every fal model serialises an integer
  duration as `"20s"` and then rejects its own string.
- **The prompt is sent exactly once.** Supagen concatenates `system_instructions` with
  message content rather than choosing, so the templates are messages-only.

Five of them are about the research, and they share a shape: the failure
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

The character pipeline has three generation routes, each a Supagen template with one version
per model. Switch with `activate_version` + `scripts/character/state.py model set`.

- **reference** (`ugc-character`, the default): MiniMax H3 Max reference-to-video, $0.08/s,
  5 to 15 s; the character's anchors and keyframe carry her identity.
- **image** (`ugc-continuation`): image-to-video from the approved keyframe or the last
  frame of the clip before; **text** (`ugc-recreation`): text-to-video, the prompt alone.
  Both take one of:

| Model | Max length | Price | A full run |
|---|---|---|---|
| **MiniMax H3 Max** (default) | 15s | $0.04/s | **$0.60** |
| Wan 3 Prime | 30s | $0.14/s | $2.80 at 20s |
| Gemini Omni Flash 1.1 | 10s | $0.10/s | $1.00 |

Length forces the choice. MiniMax unless you need more than 15 seconds.

## Requirements

ffmpeg · python 3.9+ · curl · git · [monid](https://monid.ai) (`npm install -g @monid-ai/cli`) ·
Node 22.18+ for the Atlas (it opens in setup) · a Monid key with a few dollars of credit (asked for before the first research spend, not in setup) · Claude Code or Codex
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
      supagen.py           Supagen just in time: the record, the templates a moment needs, the MCP config
      reference/           the read of a reference video: ingest, watch, transcribe, the reading
      planning/            video planning: the brief, the draft, REVIEW.md, the lock
      character/           the character pipeline: shots, generation routes, QC, composite, assembly
    requirements.txt       what install.sh installs in .venv (no package yet)
    requirements-video.txt the large video packages, installed just in time
    docs/                  annotated examples: a reading, a plan, a shot, an insert.json
    atlas/                 the Organic Factory UI and the Atlas — `ugckit atlas`, Node 22.18+
    research/              what the research phase found: <project>/<app>/<handle>/
    pipeline/              the state, and the character videos (pipeline/character/<video>/)
    brain/                 the slideshow and video lessons, read-only, shipped with the kit
    apps/                  the slideshow path, one folder per app: niche, strategy,
                           handles, production — see apps/README.md
