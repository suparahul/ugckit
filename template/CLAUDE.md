# Claude Code entry point

The orchestrator contract lives in **[AGENTS.md](AGENTS.md)**. Read it fully before
acting on anything in this project — it carries hard rules that exist because breaking
them cost real money.

Skills for each pipeline stage are in `.claude/skills/`. Invoke them by name. (Codex
reads the same folder through `.agents/skills`, a link the installer makes; both agents
read this AGENTS.md at the project root.)

Research, R0–R5, when the user has a product, a niche or an app name rather than a
video (`product`, `apps`, `network`, `harvest`, `deepen`, `teardown`). The unit of
research is an app: find up to five in the niche, then study how each is promoted.

The slideshow path, when the user has an app to grow (AGENTS.md § The slideshow path):
`product`, the research above, then `apps-learnings`, `niche-search`, `niche-hunt`,
`niche-fetch`, `niche-read`, `niche-curate` (the page's marks, after every search and refresh), `account-architecture`, `handles` (`persona-identity`),
`app-fit`, `plan`, and per post `deck`, `slideshow-review` (pass 1, then the user's go-ahead),
`images`, `callout`, `render`, `slideshow-review` (pass 2), `post`
(`posting-provider` once), `sync`; per week `read`.

Video planning (AGENTS.md § Video planning), from one finalised video idea to the locked
plan the character pipeline runs: `video-fit` (once per handle and video type),
`video-plan` (the brief), `video-script` (the draft and REVIEW.md), `video-lock` (the
user's approval, then stop), then `supagen-setup`: Supagen, for video generation, is set
up just in time after a lock, never in setup. A video idea that recreates a reference
post (a row with `Recreate`, AGENTS.md § A recreation) is read first: `reference-read`
(the cuts, the sheets, the watching layer, the transcript and pace, the breakdown, the
classification on the brain), then planned the same way, with the reading as its source.

Character videos (AGENTS.md § Character videos), every video of the kit, from a locked,
approved plan: part A once per character (`persona-identity` video half,
`character-voice`), then per video `character-shots` (the storyboard, gate A),
`character-generate` (one segment per run), `character-motion` (a motion-designed app
screen, rendered locally), `character-review` (gate B),
`character-composite` with `screens` (only with app insertion), `character-assemble` and
`character-deliver` (gate C, the finished file).

`atlas` is not a stage: it shows the user the work, in a browser. Start its server in
setup, right after the install checks, and open no page yet. As soon as the app's name is
known, make the app's workspace and open the Atlas on that app's canvas
(`/app/<slug>/canvas`, the eight phase cards), in the same turn. It is live: it stays on the
canvas for the competitor search, goes to the Atlas page's flat view for the promoter search
(`scripts/atlas.sh --open "/atlas?app=<project>#handles"`), to the niche page only
once, with Edit marks on, when the first small niche search is ready for the user's cleanup
(`/app/<slug>/niche?edit=1`), to All Posts while the harvest runs (`/posts?app=<project>`), to the app's
page at a teardown, and to what they ask about.

If this is a fresh checkout, start with the `setup` skill. The app comes first: your
first message asks about the user's app (the repo, the App Store link or the website);
in the same turn you check the tools and the brain and start the Atlas server. When the
answer names the app, you open the Atlas on its canvas (`/app/<slug>/canvas`) in that turn.
The Monid key is asked for later, right before the first search (the `apps` skill:
first how Monid is used, what it costs, and that it is spent only with their yes on a
cap; then `./ugckit key`). While that first search runs, ask which competitor apps they
already know. The user confirms the app list before the promoter search starts; the niche
search starts with it and runs at the same time (the Monid lock gives each script a turn,
one call at a time). Its keywords come from the competitor app search and the app file;
it does not wait for the teardowns. It is small (1 page a door) until the user's first
cleanup, then full depth. Do not ask them which path they want.
