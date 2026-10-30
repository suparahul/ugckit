# A reference video into the video recipes — plan and build

Status: **plan 2026-10-29, built on branch `recreation-in-atlas`** (from
`setup-research-first`). Kit files are under `template/`; runtime paths below leave out
that prefix. Nothing paid was run, and Supagen was not called.

Read for this plan: `AGENTS.md` (§ ENTRY PATHS, § Recreation 1 to 9, § Video planning,
§ Character videos, § MODELS, § THE THREE FLOWS, § TWO SCREENS, § FEEDBACK), `README.md`,
`research/ai-ugc/VIDEO-PLANNING-PLAN.md`, `ATLAS-VIDEO-STAGES-PLAN.md`,
`ATLAS-VIDEO-UI-PLAN.md`, `ATLAS-VIDEO-PAGE-CLEANUP.md` § 6; the skills `ingest`, `watch`,
`transcribe`, `breakdown`, `script`, `originate`, `generate`, `review`, `composite`,
`deliver`, `teardown`, `setup`, `supagen-setup`, `video-fit`, `video-plan`,
`video-script`, `video-lock`, `plan`, `atlas`, `character-*`; the scripts `supagen.py`,
`state.py`, `ui.py` and `ui/`, `handoff.sh`, `generate.sh`, `qc.py`, `composite.sh`,
`screen_comp.py`, `ingest.sh`, `transcribe.sh`, `watch.sh`, `templates.json`,
`doctor.py`, `ugckit`, `install.sh`, `scripts/character/*`,
`scripts/planning/video_plan.py`, `brain/VIDEO-ANATOMY.md`, `brain/video-patterns.json`;
the tests in `tests/` and `atlas/lib/*.test.ts`; and the real workspace
`organic-factory/pipeline/` (read only).

## 1. The goal

Keep every capability of the recreation path. Remove its separate pipeline: its own
stages, its own state, its own generation scripts and its own UI. After the change there
is **one** way to make a video, and the Atlas shows every step of it:

    a Kind: video row of PLAN.md (an idea in the studio)
      [Recreate: close | structure, with the row's Source as the reference]
      → reference-read (ingest, watch, transcribe, breakdown → reading.json)
      → video-fit → video-plan (the reading as its source) → video-script → video-lock
      → supagen-setup (just in time) → the character pipeline P1–P6

A reference clip is a **source** of a planned video, as a niche post is. It is not a
pipeline.

## 2. Findings that shape the design

**F1. Watch needs Supagen.** `watch.sh` runs the `video-watching-layer` template
(Gemini) on Supagen. The read of a reference runs before the plan is locked. So a
recreation idea is a second just-in-time trigger for Supagen: the read connects Supagen
and creates only `video-watching-layer`; the lock later creates the generation templates.

**F2. The character pipeline needs a `live` character.** Recreation let the prompt
describe any person. A studio idea always belongs to a handle, and the handle's character
is "your character" of the old README. A cast described only in words would change the
brain's controlled values (`cast_kind`), and with them the catalogue digest that every
brief and plan pins. It is not added (D3). The text route (D1) keeps the capability to
generate a shot with no reference picture.

**F3. One plate with cuts inside, against segments.** The recreation prompt asked one run
for the whole 15–30 s piece, with the cuts inside. The character pipeline makes one
segment per shot and cuts at assembly. Each measured shot of the reference becomes a
beat; a take longer than one run continues from the last frame (`continuity.py`).

**F4. Voice pace was measured, then only used in a prompt.** The reading writes the pace
and the camera of each shot as limits; `video-script` copies them into the beats
(`camera`, `delivery_pace`), and `character-shots` writes them into each prompt.

**F5. A plan row already names its source post.** The `Source` column of `PLAN.md` holds
the source post's handle, views and URL. A video row with `Recreate` filled recreates
that post.

**F6. `ugc-continuation` had no generator.** It was in `templates.json` and in
`supagen.py need --continuation`, and no script generated with it. The referenced flow
(`refs.json` on a whole clip) was used in practice: the four plates of the real
workspace (`hannah-pm-video-*`) ran it on `minimax-h3-reference-to-video`.

**F7. `pipeline/state/pipeline.json` stays.** It holds setup, the research ledger, the
slideshow stages and the Supagen record. Only the recreation stages 1–9, `flow`, `entry`,
the top-level `model` and the feedback commands go.

**F8. Old names are pinned by approvals.** Two delivered videos in the real workspace
(`hannah-2026-10-04-reaction-h1-x`, `latte-ragdoll-2026-10-14-reaction-x`) write the
names from before 2026-10-19 (`face_replace`, `face_replace_clip`, `generation_input:
none`) inside `plan.json` and `approval.json`, and the approvals pin those files by
sha256. Renaming them would make the approvals stale; removing the code that reads them
would break those videos. So the old names stay readable (D9). The retired *features*
(the `edit` route, its template and model) are removed.

## 3. Decisions taken

These were open; each takes the choice that keeps the most capability.

- **D1. `ugc-recreation` and `ugc-continuation` become generation routes of the character
  pipeline.** They keep their slugs (a workspace that created them in Supagen keeps them)
  and move to `scripts/character/templates.json`; their models move to
  `scripts/character/models.json`. A shot's route is the route of its `video.model`
  (`known_model_limits.<model>.route`; no new field), named in `models.json` `routes`:
  - `reference` (the default): `ugc-character`, reference-to-video, as today;
  - `text`: `ugc-recreation`, text-to-video, no references: MiniMax H3 Max ($0.04/s, 15 s),
    Wan 3 Prime ($0.14/s, 30 s), Gemini Omni Flash 1.1 ($0.10/s, 10 s). The character's
    identity is not carried: a note, never a refusal;
  - `image`: `ugc-continuation`, image-to-video: the first frame is the shot's keyframe
    approved at gate A (the character's identity, by its checksum), or, for a continuing
    shot, the previous clip's approved last frame. The same three models. This is the
    long take (Wan 3 Prime, 30 s) with the character.
  Each route has its own model record: `scripts/character/state.py model set <slug>
  <seconds>` records the slug under the route its model belongs to.
- **D2. The watching layer stays,** in `reference-read`, with Supagen set up just in time
  for it (F1). The agent also reads the contact sheets, so the report stays a second
  opinion.
- **D3. No described cast.** A recreation uses the handle's character (F2). The text
  route covers a shot that needs no reference.
- **D4. The words of a close copy are ours.** The reference's spoken words and overlays
  are shown beside ours in `REVIEW.md`; keeping them verbatim is the user's choice, noted.
- **D5. The referenced flow on a whole clip is not a route.** Research footage is never a
  generation input, except a reaction's motion copy (the kept rule). The text route and
  the motion copy keep what it was used for (a style from words, a performance from a
  clip).
- **D6. The prompt is shown, not edited, in the Atlas.** Each segment's prompt shows at
  gate A; a change is a send-back note (gate A) or a reject (gate B), and the agent
  rewrites the prompt, linted for the 5000 characters. The Atlas writes only log lines.
- **D7. Feedback is the send-back note** of each stage (it exists at the plan, the
  storyboard, each take, each composite and the cut).
- **D8. The quick generation test stays:** `supagen.py intent quick-test` is kept. The
  test is a recreation idea in a scratch app, `apps/quick-test/`, on the text route, with
  `quick_test: true` in the plan: the one plan that may generate a face with no pinned
  character, and that is never posted.
- **D9. The old names (before 2026-10-19) stay readable** (F8), only in a plan approved
  before 2026-10-19 and its shots (§ 9.2). The retired features are removed.
- **D10. `library.py` stays exactly as it is** (§ 9.6); `video-plan` takes over `originate`'s
  use of it.
- **D11. Readings live per app,** in `apps/<slug>/niche/video/readings/<key>/`, beside
  the local overlay; `<key>` is `<platform>-<post_id>`, or `file-<sha256 first 12>` for a
  supplied file.
- **D12. Close-copy tolerance:** a cut within 0.25 s, the pace within 15 %. A miss is a
  note, as everywhere in the kit.
- **D13. One release** retires the ten skills (`install.sh` `RETIRED`), with one line per
  old skill in AGENTS.md naming the replacement.

## 4. The new flow

### 4.1 The studio idea

`production/PLAN.md`, a `Kind: video` row, gets one optional column, **`Recreate`**:
`close` (a close copy: the timing pinned) or `structure` (the structure only). The
reference is the row's `Source` URL (or a `research/…` or `apps/<slug>/niche/batches/…`
post path). The `plan` skill writes it; the Atlas parses it with the other idea fields;
`video-plan` copies it into `strategy_ref.row_fields.recreate`, status `user`.

### 4.2 `reference-read`

New skill `reference-read`, scripts in `scripts/reference/`:

    scripts/reference/read.sh <slug> <source> [start-s] [length-s]   ingest + transcribe
    scripts/reference/watch.sh <slug> <key>                          the watching layer
    python3 scripts/reference/reading.py key|check|recipes|candidate|legacy ...

- **Source:** a research post folder, a niche batch post folder, or a file. A photo post
  is refused (rule 10, read from `posts.json` `images`). The video is ffprobed (rule 14).
  A research post is marked as the handle's winner in the ledger, as `handoff.sh` did.
- **The read:** the three cut bands, the contact sheets, the motion energy and the
  manifest (`ingest.sh`); the two Whisper passes and the prosody (`transcribe.sh`); the
  six-section report (`watch.sh`, Supagen); the agent's `breakdown.md` with the fixed
  precedence (the measured frames win on cuts, Whisper on words, the report on
  description; every conflict written down).
- **`reading.json`:** the source, the measured shots (times, framing, camera), the
  speech pace, the transcript, the overlays, and the classification on the brain: the
  hook job and channel with its fill, the recipe id, the beats with their real times and
  roles, the product timing; `fit` is `recipe` or `local_candidate`. `reading.py check`
  checks it and writes `reading.check.json` (its sha256 and the result), which the Atlas
  reads.
- **A clip that fits no recipe:** `reading.py candidate` adds a `local:<slug>:<id>`
  pattern, status `candidate`, to `apps/<slug>/niche/video/patterns.json`. The brief may
  select it as its recipe with status `experiment`. It never enters `brain/`; one video
  never makes a recipe.

### 4.3 Planning

The brief gets `source: {kind: "reading", reading, sha256, mode}`. The locked plan gets
`reference: {key, reading, sha256, mode}`. `video_plan.py` checks the file and its
sha256, accepts a `local:` recipe only when the overlay has it, and, in a close copy,
notes each beat time and each pace that drifts past the tolerance. `REVIEW.md` shows the
reading's beats beside the draft's. The handle's rules, its defaults, the fact checks and
"real or missing" apply unchanged.

### 4.4 Supagen and production

`video-lock` runs `supagen.py check <video>`, then `supagen-setup` creates only what the
plan needs. `supagen.py need <video>` reads each shot's route (from its `video.model`): `ugc-character`,
`ugc-recreation`, `ugc-continuation`, or a motion-copy route's template.
`scripts/character/generate.sh` runs the route; `shots.py refs` writes no `refs.json` for
a text shot and one picture (the keyframe, or the continuity frame) for an image shot.

### 4.5 The Atlas

The video page gets a **Reference** stage before the plan, for a row with `Recreate`:
the reference at its range, the cut list, the contact sheets, the transcript and the
pace, the watching report, the breakdown, the classification (hook job, recipe or local
candidate, beats with times) and the mode. The `originate` filter goes: every video row
is a planned video.

## 5. Capability inventory

| # | Capability | Before | After |
|---|---|---|---|
| 1 | Trim one segment of a long source; ask for the range | `ingest` | `reference-read`, `scripts/reference/ingest.sh` |
| 2 | Three cut bands, contact sheets, motion energy, manifest | `ingest.sh` | `scripts/reference/ingest.sh`, in the reading folder |
| 3 | Look at every sheet; slow push-in; outfit changes | `ingest` | `reference-read` (`camera: push_in`) |
| 4 | Gemini six-section report, a second opinion; captions-as-speech check | `watch`, `watch.sh`, `video-watching-layer` | `reference-read`, `scripts/reference/watch.sh`, the same template (`scripts/reference/templates.json`), Supagen just in time |
| 5 | Two-pass Whisper and prosody; hallucination drop | `transcribe`, `transcribe.sh` | `scripts/reference/transcribe.sh` |
| 6 | Reconciliation with fixed precedence; text inventory | `breakdown` | `breakdown.md`, `reading.json` |
| 7 | The tweaks: a new script, another character, an app insert | `breakdown`, `script` | the plan: our words, the handle's character, `app_insertion` |
| 8 | Simple and complex flows | `script` | `app_insertion` false; a phone segment and `character-composite` |
| 9 | Referenced flow on a whole clip | `generate.sh` `refs.json` | not a route (D5); text route and motion copy |
| 10 | Prompt craft (exact times, delivery per line, anti-monotone, green spec, phone locked, thumb from the recording, NO TEXT, continuity) | `script`, `originate` | `character-shots`, `lint_prompt.py`; plus `camera` and `delivery_pace` (F4) |
| 11 | Model choice: MiniMax H3 Max t2v, Wan 3 Prime 30 s, Gemini Omni; the active version and the local record together | `ugc-recreation`, `state.py model` | the text and image routes (D1), `scripts/character/state.py model set` |
| 12 | A piece longer than one run | `ugc-continuation` (no generator) | the image route from the last frame, and multi-segment assembly |
| 13 | One-plate generation | `generate.sh` | one segment per shot; a single take up to 30 s on the image or text route |
| 14 | Spend guards (`CONFIRM=1`, computed cost, 5000 characters, duration cap, `extensions`, messages-only) | `generate.sh` | `scripts/character/generate.sh` (the same guards, plus gate A) |
| 15 | QC numbers (cuts, green, dialogue back, pitch spread) | `qc.py` | `scripts/character/qc.py` |
| 16 | The look and the verdict | `review` | `character-review`, gate B |
| 17 | The review skill's learnings section (rule 16) | `review` | `character-review` |
| 18 | Green-screen composite, thumb occlusion, beat retiming, tuning | `composite`, `screen_comp.py` | `character-composite`, `scripts/character/screen_comp.py` (it runs an old `insert.json`) |
| 19 | Final check, preview under 25 MB, honest summary, spend | `deliver` | `character-deliver`, with the preview and the summary added |
| 20 | Review UI: projects, assets by stage, player, prompt, feedback, stages, notes, costs | `ui.py`, `ui/` | the Atlas: the studio, the Reference stage, the stage rail, D6, D7 |
| 21 | Feedback read before every stage | `feedback.jsonl` | send-back notes (D7), `review.py pending` |
| 22 | The winning post becomes the reference | `teardown`, `handoff.sh` | `teardown` writes a video row with `Recreate`, then `reference-read` (the photo-post refusal and the winner mark move into `read.sh`) |
| 23 | A niche post worth recreating | `niche-read` | a Study mark, then a row with `Recreate` |
| 24 | A script from research with no clip; the hook library; hook verbatim or a named variation | `originate`, `library.py` | `video-plan` (the rule moves in; `library.py` stays, D10) |
| 25 | The quick generation test | `setup`, `intent quick-test` | kept (D8) |
| 26 | Entry reference/research; stages 1–4 `n/a` | `state.py` | not needed: every video is planned |
| 27 | Costs and notes per project | `state.py cost`, `note` | `pipeline/character/state.json` |
| 28 | A reaction from a real reference, motion copy | `video-plan`, `bridge.py` | unchanged |
| 29 | Same look as the reference creator | prompt or refs | never: no clone of a real creator |
| 30 | "Almost every fix is stage 5" | AGENTS.md | the owning step: `video-script`, `character-shots`, gate B |

## 6. Files

**New:** `.claude/skills/reference-read/SKILL.md`; `scripts/reference/{read.sh,
reading.py, templates.json}`; moved into it with their history: `ingest.sh`,
`transcribe.sh`, `watch.sh`, `prompts/watching-layer.txt`; `docs/reading.example.json`;
`tests/reference-read/run.py`; the Atlas `lib/video-reference.ts`,
`lib/video-reference.test.ts`, `components/production/VideoReference.tsx`.

**Deleted:** the skills `ingest`, `watch`, `transcribe`, `breakdown`, `script`,
`originate`, `generate`, `review`, `composite`, `deliver`; `scripts/ui.py`, `scripts/ui/`,
`scripts/handoff.sh`, `scripts/ingest.sh`, `scripts/transcribe.sh`, `scripts/watch.sh`,
`scripts/generate.sh`, `scripts/qc.py`, `scripts/composite.sh`, `scripts/screen_comp.py`,
`scripts/templates.json`, `scripts/prompts/`, `docs/insert.example.json`. Retired items:
the `ugc-character-face-replace` template, the `edit` motion-copy route, the
`wan-2-7-edit-video` model, their checks and every line about them.

**Changed:** `AGENTS.md`, `CLAUDE.md`, `README.md`, `install.sh` (`RETIRED`, header),
`ugckit`, `requirements.txt`, `.gitignore`, `.env.example`, `scripts/state.py`,
`scripts/supagen.py`, `scripts/doctor.py`, `scripts/library.py`,
`scripts/character/{templates.json, models.json, state.py, generate.sh, shots.py,
bridge.py, lint_prompt.py, screen_comp.py, screen_track.py, qc.py, capabilities.json}`,
`scripts/planning/video_plan.py`, `docs/character/{plan.example.json, plan.schema.json,
shot.example.json}`, `docs/character-model-known.md`, `brain/VIDEO-ANATOMY.md`, the skills
`setup`, `supagen-setup`, `video-fit`, `video-plan`, `video-script`, `video-lock`, `plan`,
`teardown`, `niche-read`, `atlas`, `character-shots`, `character-generate`,
`character-review`, `character-deliver`; the Atlas files of § 4.5; the tests.

## 7. `scripts/supagen.py`

- `--recreation`, `--watch`, `--continuation` and `need_recreation()` are removed. A call
  with one of them exits with one line naming the new commands.
- New: `need --reading` (the watching layer) and `intent read:<key>`, for the read.
- `need <video>` reads each shot's route, from its `video.model` (D1).
- `intent quick-test` stays (D8); `supagen-setup` then creates `ugc-recreation` for it.
- `specs()` reads `scripts/character/templates.json` and `scripts/reference/templates.json`.
- The record of an old workspace still lists the templates the old setup made; nothing is
  deleted in Supagen. The old `model` record is read for the `ugc-recreation` version.

## 8. Migration of existing recreation projects

The real workspace holds six prompt folders, four plates (the referenced flow), two
composites, two transcripts and no recreation stage marked done. The migration is about
files:

1. Nothing is deleted or moved. The installer keeps `pipeline/`.
2. `reading.py legacy` lists each old project: what it holds and what it can become.
3. `setup` § 0 runs it once after the update and offers, per project, on the user's yes:
   a reference or transcript → `reference-read` on it (`--from-legacy`); a prompt → notes
   for `video-script`; an `insert.json` → its recording into the screen library; a
   composite of a studio post → attached to that post (`reading.py attach`, § 9.7); a
   composite with no studio post, or a plate → listed for the user, nothing made.
4. `state.py show` prints old stage values as "legacy recreation (read only)";
   `state.py set` on an old stage refuses, naming the new route.
5. Open items of `feedback.jsonl` are listed once by `reading.py legacy`.
6. A `PLAN.md` row that names `originate` is shown in the studio as a planned video with
   a note ("plan it with `video-plan`").

## 9. Decisions (the user's answers, 2026-10-30)

The user answered every open decision on 2026-10-30. None is open now, except the two paid
runs, which wait for a real case from the user.

1. **D3, no described cast: accepted as built.** A recreation uses the handle's character.
2. **D9, the old names (`face_replace`, `none`, `false`, `face_replace_clip`,
   `face_replace_frame`, `bridge.face_replace`): still read, on one condition.** No other
   user may be affected. Built and tested:
   - The old names are read only in a plan approved before 2026-10-19 and its shots
     (`bridge.old_names_allowed`: `approved.date` < `2026-10-19`).
   - A draft, a plan approved later, or a shot under such a plan is refused with them:
     `video_plan.py` (the contract check that runs before `pin` and `lock`), `bridge.py
     plan`, `shots.py validate` and `generate.sh` (before any cost). So nothing new can be
     written with the old names.
   - No retired item is offered, listed, installed or set up: no kit file names
     `ugc-character-face-replace` or `wan-2-7-edit-video`; `models.json` has no `edit` route
     and no `face_replace` block; every route's template is a kit template, so
     `supagen.py need` can ask only for those. The Atlas shows no old name; it only reads
     them, to show an old video's cost and stage as a motion copy.
   - Tests: `tests/video-planning` (8 new: a draft, and a plan approved later, with each
     old name are refused; a plan approved before 2026-10-19 is not) and
     `tests/character-bridge` (the old names refused in a plan approved after 2026-10-19,
     in a shot under a new plan and in refs.json under a new plan, at `bridge.py`,
     `shots.py` and `generate.sh`; `retired_inert_test`: the kit files, `models.json`, the
     templates and the Atlas).
   - Two lines stay with the old name and are inert: `brain/video-patterns.json`
     `capabilities.bridge.face_replace` (a definition that no code reads; changing the
     brain file changes the catalogue digest that every brief and draft pins, which would
     affect every user) and the readers' fallbacks for a `models.json` or
     `capabilities.json` not updated yet (the installer replaces both).
   - In the real workspace only two videos use the old names
     (`hannah-2026-10-04-reaction-h1-x`, approved 2026-10-04, and
     `latte-ragdoll-2026-10-14-reaction-x`, approved 2026-10-14). Both are before the date.
3. **D4, the reference's words: accepted.** Ours by default, the reference's words shown
   beside them, verbatim only on the user's choice.
4. **D5, the referenced flow: accepted.** Dropped as a route.
5. **D6 and D7, prompts and notes in the Atlas: accepted.** The prompt is shown, not
   edited. Feedback is the send-back note of each stage, inside the normal Atlas flow: plan,
   keyframes, takes, cut.
6. **D10, the hook library: kept exactly as it is.** `scripts/library.py`, its commands,
   its output, `LIBRARY_DIR`, `ugckit library` and the `doctor.py` check are unchanged in
   behaviour and interface. The only changes are the references that named the retired
   `originate` skill, which now name `video-plan`: the `library.py` docstring and its
   "LIBRARY_DIR is not set" message (one line each), the `.env.example` comment and the
   `doctor.py` "not set" line. The `video-plan` skill now carries the library commands
   that `originate` listed (`stats`, `templates`, `hooks`, `formats`, `mechanics`,
   `teardowns`). Nothing else that uses `library.py` changed (checked with
   `git grep library.py LIBRARY_DIR` against the branch point `24c548e`).
7. **The old composites (`catwise-handheld-*-3`): attached to their studio posts.** No
   archive and no migration for a composite with no studio post. Nothing deleted.
   - `reading.py legacy` finds a composite's post from its `insert.json` source
     (`apps/<slug>/production/files/<post>/`) and the post's video from the `PLAN.md` row
     of that date and handle. `reading.py attach <project> <video_id>` copies the
     composite to `pipeline/character/<video_id>/final/` with a `delivery.json` marked
     `manual_display_entry` (the studio's form for a video made outside the pipeline;
     `approved: null`). The Atlas reads that mark from `delivery.json` too.
   - Both composites of the real workspace belong to a studio post, and both are attached:
     `catwise-handheld-hannah-3` → the 10-14 MID post of hannah
     (`hannah-2026-10-04-reaction-h1-x`, `files/2026-10-14-hannah-3`);
     `catwise-handheld-latte-3` → the 10-14 MID post of latte
     (`latte-ragdoll-2026-10-14-reaction-x`, `files/2026-10-14-latte-3`). No composite is
     without a post.
8. **D8, the quick test: kept as built.**
9. **D11 and D12, the reading folder and the tolerance: kept as built.**
10. **The paid runs** of the text route and the image route (the image route's first frame
    is UNVERIFIED): not run. The user will give a real case for them later.

## 10. Build log

Branch `recreation-in-atlas`, from `setup-research-first` at `24c548e`. Not pushed.

| Commit | What |
|---|---|
| Plan | this file |
| Retired items | the `ugc-character-face-replace` template, the `edit` motion-copy route, the `wan-2-7-edit-video` model, their checks (bridge, shots, generate, supagen), their lines in the skills, AGENTS.md, `docs/character-model-known.md`, `capabilities.json`; an unknown route is now refused by name. The bridge test workspace records Supagen (it fixes the two failures the base branch had) |
| Atlas | the `Recreate` column, the reference key, the Reference stage before the plan, the reading media, `originate` rows kept with a warning (a helper agent built it; 7 new tests) |
| The read | `reference-read`, `scripts/reference/` |
| Planning | the brief's `source`, the plan's `reference`, the close-copy notes, local recipes, `camera` and `delivery_pace`, REVIEW.md § The reference |
| Routes | the text and image routes in `generate.sh`, `shots.py`, `state.py`, `models.json`, `templates.json`; `supagen.py` `--reading`, `--quick-test`; the quick test; route tests |
| The recreation pipeline removed | the ten skills, the scripts, the Review UI, the stage folders, the stages in `state.py`; `doctor.py`, `ugckit`, `requirements.txt`, `.gitignore`, `.env.example`, `install.sh` (`RETIRED`), `setup` (the 0.5.0 migration), `teardown`, `product`, `apps`, `niche-read`, `atlas`, AGENTS.md, CLAUDE.md, README.md, VERSION 0.5.0; `tests/reference-read/` |

Tests (all offline; nothing generated, Supagen not called): `tests/character-bridge` 396
of 396 (380 before, with 2 failing on the base branch), `tests/reference-read` 33 of 33
(new), `tests/video-planning` 43 of 43, `tests/reaction-library` 20 of 20,
`tests/niche-marks` 12 of 12, Atlas `npm test` 217 of 217 (210 before), `tsc --noEmit`
clean.

The user's answers (2026-10-30, § 9): the old names read only in a plan approved before
2026-10-19 and refused everywhere else; the retired items proved absent; `library.py` kept
exactly, `video-plan` carries its commands; `reading.py attach` and the two composites of
the real workspace attached to their studio posts (copies, `approved: null`). Tests:
`tests/character-bridge` 404 of 404, `tests/reference-read` 39 of 39 (with `--venv`),
`tests/video-planning` 51 of 51, `tests/reaction-library` 20 of 20, `tests/niche-marks`
12 of 12, Atlas `npm test` 218 of 218, `tsc --noEmit` clean.

Not done here: no paid run. The image route's first frame and the text route on a real
Supagen workspace are unverified until one paid run each, with the user's yes. The
migration was not run on the real workspace (`organic-factory`); `reading.py legacy` lists
what it will offer there: six prompt folders, four plates, two composites, two
transcripts.
