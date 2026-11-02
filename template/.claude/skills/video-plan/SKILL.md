---
name: video-plan
description: Video planning, step 2 — one finalised video idea (a handle, a date and the row in the user's plan) into brief.json — every anatomy slot chosen, the recipe, the cast, set and narrator, the facts, the screens and assets needed, the missing inputs, and up to three hook alternatives inside the chosen hook job. No script for the writing; video_plan.py checks it. No cost.
---

# Video planning, step 2 — the brief

    python3 scripts/planning/video_plan.py catalogue <slug>     the taxonomy version and digest to pin
    python3 scripts/planning/video_plan.py brief <brief.json>    the check; must pass
    python3 scripts/planning/video_plan.py reactions <slug> [--job <hook job>] [--grep <word>]
                                                                 the reaction library, then real
                                                                 reaction posts in research
    python3 scripts/planning/reactions.py add|describe|fill ... the library (see its --help)

Input: one finalised idea — the handle, the date (or the row number of an undated week) and
the row of the user's plan. The idea is already chosen; this step does not choose it.
`strategy/VIDEO-FIT.md` must have the handle's section for this video type; if not, run
`video-fit` first.

## Read, in this order

1. The fit: the handle's section of `strategy/VIDEO-FIT.md` for this video type.
2. The row: the exact row of the user's plan, verbatim, and the handle's hook table. In
   `production/PLAN.md` a video row carries its idea fields in their own columns (the `plan`
   skill, "A video row"): `Video type`, and optionally `Hook`, `Hook job`, `Length`,
   `Recreate`. Copy them into `strategy_ref.row_fields`. A filled one is the user's decision: keep it verbatim, as a
   choice with status `user`; an empty one is yours to choose.
3. The brain: the hook job and the recipe in `brain/video-patterns.json`, the slots in
   `brain/VIDEO-ANATOMY.md`; the local overlay when it exists.
   **A recreation** (the row's `Recreate` is `close` or `structure`): its reading first,
   `apps/<slug>/niche/video/readings/<key>/reading.json` with `breakdown.md` (the
   `reference-read` skill; no checked reading yet, run that skill first).
4. The handle's world, characters, narrators; the app's screen library and `APP.md`;
   `PRODUCT-SCREENS.md` for which screen answers the video's story (its **Fits**, **Does
   not fit** and **Corrections** lines), chosen here, in the brief, never later. No file
   yet (no deck has run): write it first, as the `deck` skill § The product screens says.

## The video id

`<short>-<YYYY-MM-DD>-<few words>` for a dated row (`hannah-2026-10-05-reaction-h5`);
`<short>-w<week>-<nn>-<few words>` for an undated one (`nicole-w1-01-gratitude-vettech`).
Lowercase, digits and hyphens. It is the folder name here and under `pipeline/character/`.

## Write `apps/<slug>/production/video-plans/<video>/brief.json`

    {
      "brief_version": 1,
      "video_id": "...", "app": "<slug>", "product_name": "<as APP.md>", "handle": "@...",
      "date": "YYYY-MM-DD or null",
      "strategy_ref": {"file": "...", "section": "...", "row": "<the row, verbatim>",
                       "disposition": "scheduled|candidate|stopped|avoid",
                       "post": "<YYYY-MM-DD>/<short>/<n>: the studio's post key, for a PLAN.md row",
                       "row_fields": {"video_type": "...|null", "hook": "...|null",
                                      "hook_job": "...|null", "length": "...|null",
                                      "recreate": "close|structure|null"}},
      "source": {"kind": "reading", "key": "<platform>-<post_id>",
                 "reading": "apps/<slug>/niche/video/readings/<key>/reading.json",
                 "sha256": "...", "mode": "close|structure"},
                (only for a recreation: the row's Recreate; leave it out otherwise)
      "taxonomy_version": "...", "catalogue_digest": "sha256:...", "local_overlay": null,
      "idea": "<one line>", "viewer_moment": "<one concrete situation>", "topic": "...",
      "metric": "<how the objective is read>",
      "anatomy": {
        "objective": "...", "distribution": "organic", "lane": "...", "filming_format": "...",
        "hook": {"job_id": "...", "channel": "...", "framing": [], "fill": {<the job's slots>}},
        "recipe_id": "...", "proof": {"kind": "...", "fact_refs": []},
        "product": {"role": "...", "name_locations": [], "speech_count": 0, "timing": "..."},
        "app_presence": "...", "viewer_task": "read|recognise|believe|null", "close": "...",
        "cast": {"kind": "human|mascot|none", "visibility": "face|hands_only|subject_only",
                 "characters": ["<id>@v<n>"], "narrator": null},
        "media": {"origin": "generated|supplied|mixed", "layout": "sequence|..."},
        "world": {"set_ids": [], "outfit_ids": [], "subject_ids": []},
        "series": "standalone", "comparison_mode": null,
        "length_band": "10|15|20|30|35-60", "length_s": 10,
        "experiment": {"axis": "none", "base_video_id": null}
      },
      "choices": [{"slot": "...", "value": "...", "status": "user|evidence|claimed|experiment|inherited",
                   "source_ids": [], "reason": "..."}],
      "hook_alternatives": [{"id": "h1", "job_id": "<the chosen job>", "text": "...", "channel": "...",
                             "fill": {...}, "note": "why, and what it changes"}],
      "selected_hook": "h1",
      "reaction_reference": {"post_id": "...", "platform": "tiktok", "handle": "@...",
                             "post_dir": "research/<project>/<app>/<handle>/<post>",
                             "video": "<post_dir>/video.mp4", "notes": "<post_dir>/notes.md",
                             "start_s": 0.0, "end_s": 2.9, "burned_in_text": "<text, where> or null",
                             "library_id": "<rx-... from library/reactions/, or null>",
                             "why": "...", "candidates_seen": []},
                            (only with hook channel "reaction"; null when none is found)
      "facts": [{"id": "f1", "claim": "...", "source": "<title, url or section>", "verified": false}],
      "screens_needed": [{"screen_id": "...", "job": "...", "hero_proposed": "...", "status": "indexed|missing",
                          "demo_source": "recording|still|motion_design", "demo_source_reason": "<why>"}],
      "assets_needed": [{"id": "...", "kind": "clip|still|screen|audio", "origin": "...", "what": "...",
                         "path": null, "status": "present|missing"}],
      "missing_inputs": [{"id": "...", "what": "...", "owner": "founder|part_a|capture|production",
                          "blocks": "lock|production"}],
      "capability": {"route": "<e.g. T → R>", "requires": [], "gaps": []},
      "limitations": ["..."]
    }

## Rules

- **The row's fields are the user's.** For each filled field of `row_fields`, a choice with
  status `user`: `video_type` as `filming_format` (or `hook_channel` for `reaction`), `hook` as
  `hook_text` (h1, verbatim, selected), `hook_job` as `hook_job`, `length` as `length_band` (or
  `length_s` for seconds), `recreate` as `reference_mode` (and the brief's `source`).
  `video_plan.py brief` checks each one. `post` is the row's key in the
  studio (`<date>/<short>/<n>`, n the row's order that day for the handle): the Atlas finds the
  video by it. A row from another file has no `post` and `row_fields` null.
- **A recreation takes its reading as its source** (the plan, `REFERENCE-INTO-RECIPES-PLAN.md`).
  The reading's hook job, recipe and beat roles are the choices, with status `user` (the
  user chose to recreate) and the reading's key as the source id. With `close`, also the
  beat times, the cut times, the length, each shot's camera and the pace (`video-script`
  writes them; `video_plan.py` notes a beat more than 0.25 s off, or a pace more than 15 %
  off). With `structure`, only the hook job, the recipe and the beat order; the times are
  planned in the length band. Never pinned, in either mode: the cast (the handle's
  character, never the reference's person), the set, the narrator, the app's screens (the
  real ones). The words are ours, written for the handle and the app; the reference's words
  are shown beside ours in REVIEW.md, and keeping them verbatim is the user's choice,
  recorded. A fill the reference states (an elapsed time, a result, a quote) is not a fill
  for this video: the handle's facts or a missing input. Every rule below still applies:
  the handle's rules first, its defaults, the fact checks, real or missing. A reading whose
  `fit` is `local_candidate` gives `recipe_id` `local:<slug>:<id>` with status `experiment`
  and `experiment.axis` named: the video is an experiment, and the brain is unchanged.
- **A hook from research is quoted or named.** A hook taken
  from a teardown, a niche post or the hook library (`scripts/library.py`, when
  `LIBRARY_DIR` is set) is the source's words verbatim, typos and capitals kept, or a stated
  variation that names what it varies. Never attach a view count to a line that did not
  earn it. The hook library, wherever `LIBRARY_DIR` points (it was the `originate` skill's
  input; it is unchanged):

      scripts/library.py stats                              what is in it
      scripts/library.py templates --format video --top 8   the hook structures, ranked
      scripts/library.py hooks --template <id> --top 20     every real hook using one
      scripts/library.py formats                            what the video actually IS
      scripts/library.py mechanics                          how the product gets on screen
      scripts/library.py teardowns                          other apps' full write-ups

  Query it; never read `hooks.jsonl` directly. It is thousands of lines.
- **The plan's words first.** A hook the plan writes is hook alternative h1, verbatim. Up to
  two more alternatives, inside the same hook job and the same body, each a different idea
  (not a changed noun), each with its reason. Never more than three; never a bank.
- **Fill slots from the plan, product facts or a source.** An elapsed time, a result, a
  credential, a request or a quotation that nobody gave is a missing input, not a fill.
- **Every slot has a value and a status.** Inherited and `user` slots name their source; an
  `experiment` slot says what the test is. Exactly one experiment axis at most.
- **Real or missing.** A screen not in the library is `missing` with the hero text the plan
  proposes, marked proposed. A real cat with no footage yet is a missing `capture`. A
  character not `live` is a `part_a` dependency; planning never starts casting.
- **The demo source of each app screen** (founder, 2026-10-19), chosen here for every
  screen the video shows, in this order:
  1. **`recording`**: a real screen recording of the screen library
     (`apps/<slug>/screens/`) that shows the screen and its event. Always first: it is the
     real app, and it can sit on a phone in a hand.
  2. **`still`**: a real still of the library, when nothing on the screen needs to move.
  3. **`motion_design`**: no recording or still shows it. The app's real screens are rebuilt
     in code from `PRODUCT-SCREENS.md` and the app's code and in-app text, animated and
     rendered full screen at 1080x1920 (`character-motion`). It needs no recording, so it is
     the least effort for the user, but it fills the frame and looks more like a promotion
     than a hand holding a phone. Only for a screen `PRODUCT-SCREENS.md` describes. Full
     screen (framing `app_screen`, R or P) by default; on a phone plate or in a panel it is
     the user's choice (2026-10-21): say the trade-off (a drawn screen in a filmed hand can
     look pasted on) and record it. For the result of a `live_use` video it is the user's choice
     (2026-10-21): say the trade-off (it looks more like an advert than a real recording)
     and record it; the bridge only notes it. A live_use video with a generated input and
     no paired recording is allowed the same way.
  Write the choice in `screens_needed` (`demo_source`), and for motion design the reason in
  the user's terms in `demo_source_reason` ("no recording of the reveal flow yet; recording
  it needs a real upload"). A missing recording that the user could make is still listed
  under missing inputs (owner `capture`), so the user can choose to record it instead.
  `video_plan.py brief` notes motion design without a reason, or for a screen the library
  already has (2026-10-21: the user's choice, never refused).
- **Guidance, not gates** (2026-10-21). Any length (the bands are guidance), a recipe
  outside its listed lanes or formats (say why in the choices), more than three hook
  alternatives or one outside the hook job: each is a note. At least one hook alternative
  is still needed.
- **Founder questions stay the founder's.** Where the plan leaves a decision open (face or
  hands, which cat, an identity), choose the option that needs the fewest new inputs, mark
  the choice `experiment` or `user`-pending with the recommendation, and list it under
  missing inputs with owner `founder`.
- **Facts are cited.** A health, risk, product or numeric claim is a fact with a source;
  `verified` stays false until someone checks it against the source.
- **A reaction hook is never spoken** (user decision, 2026-10-03). A row that says reaction,
  a reacting face or "I just found this??" takes hook channel `reaction`: a silent face, the
  hook as text. Every hook alternative is a `reaction` text.
- **A reaction comes from a real reference, never from the writer** (user decision,
  2026-10-03). Look in this order, and stop at the first that fits:
  1. **The user's pick.** A `reaction.pick` line in `apps/<slug>/production/log.jsonl` for
     this video (`data.video`, `data.entry_id`; no `actor`): the user chose a library entry
     in the Atlas (the Reactions page, or Choose a reaction on the plan). Use it. If it does
     not fit the hook job or the handle, say why and ask; never replace it in silence.
  2. **The reaction library.** Run `video_plan.py reactions <slug> --job <hook job>` (add
     `--grep` with the hook's words). It lists `library/reactions/reactions.json` first:
     `kept` entries (the user kept them), then `proposed` ones (an agent added them), with
     the length, the tags and the expression beats. Open the
     preview sheet of the best ones and play the range.
  3. **The research.** The same command then lists downloaded posts in
     `research/<project>/…/<post>/` and `apps/<slug>/niche/batches/<date>/<handle>/<post>/`
     whose notes describe a reaction and that are not in the library. Read the notes of the
     best matches. Look at the frames: `ffmpeg -t 5 -i <video> -vf
     "fps=4,scale=270:-1,tile=6x3" -frames:v 1 <scratch>/sheet.jpg` writes one contact sheet
     to a scratch folder, free and local. If you use one, first add it to the library:
     `reactions.py add <post_dir> <start> <end> --tags ...`, then `describe` with what you
     saw in the frames, then `fill`. It goes in as `proposed`.

  Pick the reaction that does the same hook job, with no speech, and fits the handle's set.
  Copy the entry into `reaction_reference`: `library_id`, the post (`post_id`, `platform`,
  `handle`, `post_dir`, `video`, `notes`), its exact range (`start_s`, `end_s`) and its
  burned-in text as one line with its place. List the other entry ids you looked at in
  `candidates_seen`. `why` is your own words. A range other than the entry's needs
  `library_differs` with the reason (the brief check refuses it otherwise). Never write
  to a research folder, and never set an entry to `kept`: only the user keeps one.
- **No reference, no plan.** When no downloaded post fits, `reaction_reference` is null and
  the missing input `{"id": "reaction_reference", "owner": "founder", "blocks": "lock"}`
  says what to download. Never describe a made-up reaction.
- **The reference gives the performance, never the identity.** The face is the handle's
  approved character. **Every reaction is a motion copy** (founder, 2026-10-19): production
  makes the character's first frame from the hero and the clip's first frame, and the video
  model moves it with the exact clip range. So the clip's pose, motion, timing and camera
  are in the video: choose a range that suits the handle, with no speech, and no burned-in
  text if possible (production crops text at an edge; text mid-frame can only be blurred).
  A visible face is not needed. Write the visible text and where it is in
  `burned_in_text`, or null. It is not a question to ask.
- Pin `taxonomy_version` and `catalogue_digest` from `video_plan.py catalogue <slug>`.

## Finish

Run `video_plan.py brief <brief.json>` until it says ok. Show the user the brief in a few
lines: the idea, the hook (selected and alternatives), the recipe, the cast, the missing
inputs. A choice that needs their decision is asked now, with the recommendation. Then run
`video-script`.
