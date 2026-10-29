---
name: video-script
description: Video planning, step 3 — the brief into plan.draft.json and REVIEW.md: one full script with the exact words, the delivery, the visible action and the time of every beat, the timed overlays, the app screens and the proof. The video's equivalent of a deck's text before its pictures. One script, not a bank. video_plan.py checks the contract and writes REVIEW.md. No cost.
---

# Video planning, step 3 — the script

    python3 scripts/planning/video_plan.py check  <plan.draft.json>   the planning contract; must pass
    python3 scripts/planning/video_plan.py review <plan.draft.json>   writes REVIEW.md from the exact draft
    python3 scripts/planning/video_plan.py ready  <plan.draft.json>   what is still missing (changes nothing)

Input: `apps/<slug>/production/video-plans/<video>/brief.json`, checked. Output, in the same
folder: `plan.draft.json` (the v2 plan, without `approved`) and `REVIEW.md` (written by the
script, never by hand).

## Read, in this order

1. The brief, every field. The selected hook is the one written; the alternatives are not.
2. The recipe's beats in `brain/video-patterns.json` and the slot rules in
   `brain/VIDEO-ANATOMY.md`.
3. The character's voice profile (`creator.json` `voice_profile`: one opener, the words she
   never says) or the narrator's profile; the handle's `HANDLE.md` voice.
4. The real screens in `apps/<slug>/screens/screens.json`: the job, the events, the hero
   text exactly as the app shows it. For a screen the brief gives `demo_source`
   `motion_design`: its section of `apps/<slug>/PRODUCT-SCREENS.md` (**Shows**, **Source**,
   **In-app text**, **Corrections**) and the app code it names. Supplied clips: their source
   metadata and ranges.
5. **A recreation** (the brief has a `source`): the reading (`reading.json`, `breakdown.md`,
   `transcript.txt`, `prosody.txt` in its folder). Its beats, shots and pace are the
   skeleton you write over.

## Write `plan.draft.json` — the v2 contract

Keep every v1 field of `docs/character/plan.example.json` with its meaning; add the v2
fields. Production's check is `scripts/character/bridge.py`; the schema, when shipped, is
`docs/character/plan.schema.json`.

    {
      "schema_version": 2, "revision": 1,
      "video_id": "...", "app": "<slug>", "handle": "@...",
      "characters": ["<id>@v<n>"] or [],
      "format": {"dimension": "9:16", "length_s": <number>},
      "app_insertion": true|false,
      "script": [{"id": "l1", "speaker": "<character id>|vo", "line": "<frozen words>",
                  "delivery": "<which word lifts, where it slows, the breath>"}],
      "beats": [{"id": "b1", "role": "<recipe role>", "start_s": 0, "end_s": 4,
                 "lines": ["l1"], "action": "<what the viewer sees>",
                 "performance": "on_camera|voiceover|silent_action",
                 "framing": "face|hands_only|subject_only|app_screen", "layout": "sequence|split_screen|picture_in_picture",
                 "media_origin": "generated|supplied|mixed",
                 "app_on_screen": false, "screen_id": null, "viewer_must": null,
                 "demo_source": null, "demo_source_reason": null, "screen_story": null,
                 "fact_refs": [], "source_asset_ids": [], "subject_ids": [], "set_id": null,
                 "camera": "static|push_in|handheld|pan|cut_in (optional)",
                 "delivery_pace": {"wpm": <number>, "longest_pause_s": <number>} (optional)}],
      "reference": {"key", "reading", "sha256", "mode"} (a recreation only: the brief's source;
                    pin fills the sha256),
      "set": {"<character>": "<set-id>"}, "outfit": {"<character>": "<outfit-id>"},
      "hero_strings": {"<screen id>": "<exact string, or null until the real screen is indexed>"},
      "source": "<the plan row and the source post or research>",
      "editorial": {"objective", "distribution", "lane", "filming_format",
                    "hook": {"job_id", "channel", "framing": []}, "recipe_id",
                    "product": {"role", "name_locations": [], "speech_count", "timing"},
                    "app_presence", "proof": {"kind", "fact_refs": []}, "close", "cast_kind",
                    "narrator_ref", "series", "comparison_mode",
                    "experiment": {"axis", "base_video_id"},
                    "strategy_ref": {<the brief's strategy_ref object, copied>}, "evidence_ids": [],
                    "taxonomy_version", "catalogue_digest"},
      "overlays": [{"id", "role", "text", "start_s", "end_s", "placement", "panel_id", "fact_refs"}],
      "reaction_refs": [{"id": "rx1", "post_id", "platform", "handle", "post_dir", "video_path",
                         "video_sha256": null, "start_s", "end_s", "notes_ref",
                         "generation_input": "motion_copy", "burned_in_text": null,
                         "library_id": null, "library_differs": null,
                         "permission_ref": null}],   (permission_ref optional; never required)
      "assets": [{"id", "kind", "origin", "path", "sha256", "source_url", "permission_ref",
                  "subject_ids", "set_ref", "trim_s", "screen_id", "paired_input_ref"}],
      "narrators": [{"id", "kind", "character_ref", "voice_ref", "source_ref", "credential_ref"}],
      "publishing_note": {"caption", "bio_ref", "music_note"}
    }

A value that only a real input can give (a hero string, a file path and checksum, a measured
live time) is `null`, never `<…>`, and the brief lists it under missing inputs. `ready`
reports every one.

## How to write it

- **A recreation writes over its reading.** `close`: one beat per reference beat, the same
  roles, start and end times (within 0.25 s), the length, each beat's `camera` from its
  shots, and each spoken beat's `delivery_pace` from the reference's pace (within 15 %); the
  overlays at the reference's times with our text. `structure`: the same roles in the same
  order, times planned in the length band. Our words, for the handle and the app: the
  reference's words stay in REVIEW.md beside ours, and are used verbatim only when the user
  chooses it (record it in the brief's choices). `video_plan.py check` notes each drift; the
  user's choice stands.
- **Beats are the recipe's roles, in order** (guidance: a structure the user wants is
  noted, never refused, 2026-10-21). Several beats may share a role where the
  recipe repeats it; a beat is a semantic job, not a shot. Beats meet end to start, from 0
  to the length; simultaneous media are panels inside one beat.
- **Exact words, a person's words.** Read every line aloud. About 15 words per 4 s of its
  beat at most (above it is a note: it may sound rushed); leave room for a breath where the delivery needs it. The voice profile's never-say
  words never appear. No filler closer.
- **Every beat has an action**: what the viewer sees, concrete enough for P1 to cut and for a
  reviewer to check. Silent beats say what moves.
- **The app is real.** An app beat names its `screen_id` and `viewer_must`; the hero string
  is copied from the real screen, never from the plan's proposal. No overlay carries the
  app's words.
- **The demo source is the brief's** (`screens_needed` `demo_source`, `video-plan`): a real
  `recording` or `still` of the screen library, or `motion_design`. Write it on each app
  beat as `demo_source`, with the brief's `demo_source_reason` word for word for motion
  design. A real recording is always preferred; never change the brief's choice to motion
  design here. In a `live_use` video the user may pick a generated input and a
  motion-designed result (2026-10-21): write it, with no `paired_input_ref`; the bridge
  notes the trade-off (it reads as staged and looks more like an advert) and never refuses it.
- **A motion-designed beat** is framing `app_screen` (an R or P segment), with no source
  asset, or (the user's choice) the screen of a phone plate or a panel, framed as that
  beat is, and a `screen_id` of its own (never a library row's: `screens_needed` names it).
  Its `screen_story` is the whole screen, step by step; production renders exactly it and
  nothing else (`character-motion`):

      "screen_story": {"screens": ["<a ## heading of PRODUCT-SCREENS.md, exactly>"],
                       "rebuilt_from": ["code <path>", "screenshot <file>"],
                       "steps": [{"at_s": 0, "screen": "<one of screens>", "action": "appear",
                                  "target": null, "shows": ["<every string on screen, word for word>"]},
                                 {"at_s": 1.5, "screen": "...", "action": "tap", "target": "Continue",
                                  "shows": ["..."]},
                                 {"at_s": 2.4, "screen": "...", "action": "result", "target": null,
                                  "shows": ["..."]}],
                       "fit": "pad"}

  `at_s` is seconds from the beat's start; the first step is at 0 and each one after the
  step before. `action` is appear, tap, scroll, swipe, type, result or hold; a tap, a
  scroll, a swipe and typing name their `target`. `shows` lists every in-app string the
  screen shows at that step, within the screen's **In-app text** rule: what the app really
  shows for this post (the subject's own name and data), never a new label, button or
  line. Give each step time to be read (about 3 words a second), and the result the
  longest. The hero string (`hero_strings`, when the viewer must read) is one of the
  strings of a step. `fit` pad (the default) keeps the whole phone screen at the frame's
  height; crop fills the width. `video_plan.py check` refuses a screen that
  PRODUCT-SCREENS.md does not describe, a library screen, a missing reason, an empty
  step, a tap without its target, and a hero string the story does not show.
- **The name**: count the lines that say it; `speech_count` and `name_locations` agree with
  the words. The first beat does not name the app unless product timing is `opening`.
- **Numbers and claims** carry `fact_refs` to the brief's facts, or come from the real screen.
- **Overlays**: exact text, start and end, placement never in the caption band, up long
  enough to read (words ÷ 3 s). A spoken hook needs no hook overlay; a text or reaction hook needs one
  in the first beat.
- **A reaction hook is never spoken.** Its first beat is `silent_action`, `face`, no line,
  no voice-over; the hook is the overlay. The beat carries a `reaction` block written from
  the brief's reference, never from imagination:

      "reaction": {"ref_id": "rx1", "framing": "<shot size and angle, what is in frame>",
                   "camera_distance": "<e.g. arm's length, about 40 cm>", "camera": "<handheld, sway, cuts>",
                   "expression_beats": [{"start_s", "end_s", "ref_s": [a, b], "face", "eyes",
                                         "head", "hands"}]}

  Watch the reference range (a contact sheet at 4 frames a second). Each expression beat
  copies one stretch of it (`ref_s`, in the post's time) into video time; together they
  cover the beat. Describe movement and expression only, never the reference creator's
  face, hair, clothes or room: the face is the handle's character. `reaction_refs` records
  the post. `generation_input` is always `"motion_copy"` (founder, 2026-10-19): production
  gives the clip range to the video model with the character's approved first frame, and
  the clip gives the motion and the timing. The expression beats are the gate-B checklist.
  A motion-copy beat lasts exactly `end_s - start_s`, has `set_id` null (its first frame is
  made from the clip's), and its `framing`, `camera_distance` and `camera` describe the clip
  as it is. A visible face is not needed. Never write `"written"` yourself: only the user names
  that route, after a failed motion take or up front, with their words in `written_reason`
  (`video_plan.py pin` stores a default reason when it is empty). With no reference, `reaction` is null and `ready` blocks the lock.
- **A reference from the reaction library** (the brief's `reaction_reference.library_id`):
  copy the entry (`library/reactions/reactions.json`) into `reaction_refs` with the same
  `library_id`, post, range and `video_sha256`; `library_differs` only when the brief has
  it. Its `expression_beats` are already timed from the range's start: each becomes a
  beat's expression beat with `ref_s` = [entry `start_s` + its `start_s`, entry `start_s` +
  its `end_s`], and its face, eyes and head as written; check them against the preview
  sheet. `generation_input` is `"motion_copy"`, the same as for every reference. An entry
  with no expression beats yet: watch the range and write them, then
  `reactions.py describe` the entry with the same beats.
- **Full-screen app beats** are framing `app_screen`.
- **Cast and world**: the exact fixed subjects of each beat, by id; one set and one outfit
  per generated character; a real animal only in supplied beats.
- **Feasibility, not shots.** Generated stretches of 3 s or more; supplied clips inside their
  ranges; a 35–60 s video in several segments joined at sentence ends. P1 decides the cut.

## Finish

1. `video_plan.py check` until it says ok.
2. `video_plan.py review` writes `REVIEW.md`: the slots and reasons, the full words, the beat
   timeline, the name and placement, the overlays, the bindings, the facts, what is still
   needed, and the content digest.
3. Show the user `REVIEW.md` in full. Changes go into the draft; raise `revision` once a
   revision has been shown, then `review` again. Then run `video-lock`.
