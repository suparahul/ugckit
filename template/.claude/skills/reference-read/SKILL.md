---
name: reference-read
description: The recreation route, step 1 — read the reference video a studio idea recreates (a Kind video row of PLAN.md with Recreate close or structure; the reference is the row's Source). Measure it (the segment, the cuts, the contact sheets, the motion), watch it with the video-watching-layer template, transcribe it with the pace, reconcile the three into breakdown.md, and classify it on the brain in reading.json — the hook job, the recipe (or a local candidate), the beats with their real times, the shots with their camera, the pace as limits. video-plan then takes the reading as its source. Local and free, except the watching layer (about a cent, Supagen just in time).
---

# The recreation route, step 1 — read the reference

    scripts/reference/read.sh <slug> <source> [start-s] [length-s]   the segment, cuts, sheets, transcript, pace
    scripts/supagen.py check --reading                              the watching layer is ready
    scripts/reference/watch.sh <reading-dir>                        the six-section report (about $0.01)
    python3 scripts/reference/reading.py recipes                     the twelve hook jobs and the eight recipes
    python3 scripts/reference/reading.py check <reading.json>        must say ok; the Atlas reads its result
    python3 scripts/reference/reading.py candidate <reading.json>    a clip that fits no recipe

A recreation is a planned video like any other. The studio idea says that it recreates a
reference: a `Kind: video` row of `production/PLAN.md` with `Recreate` = `close` (a close
copy: the timing pinned) or `structure` (the structure only), and the reference in its
`Source` (a TikTok or Instagram post URL, or a post folder under `research/` or
`apps/<slug>/niche/batches/`). This skill reads it; `video-fit`, `video-plan` (the reading
as its source), `video-script` and `video-lock` plan it; `supagen-setup` and the character
pipeline make it. The Atlas shows the reading as the video's **Reference** stage.

## 1. Find the source

The row's `Source`. A URL of a post already downloaded: find its folder (`research/<project>/
<app>/<handle>/<post_id>/` or `apps/<slug>/niche/batches/<date>/<handle>/<post_id>/`). Not
downloaded yet: fetch it with `niche-fetch` (say its figure first, rule 9), then read the
folder. A file the user supplies: copy it into `apps/<slug>/niche/video/supplied/` first,
and read that.

## 2. Measure — `read.sh`, local, free

It refuses a photo post (rule 10: the slides are in `posts.json` `images`; there is no
video) and a file with no video stream (rule 14). A source longer than about 30 s: ask the
user which range is recreated, then pass the start and the length. One continuous piece,
usually 10–30 s.

It writes the reading folder `apps/<slug>/niche/video/readings/<key>/` (`<key>` is
`<platform>-<post_id>`, or `file-<sha256 first 12>`): `source.json`, `seg.mp4` (everything
below describes this), `scene-scores.tsv`, `cuts-hard.txt`, `cuts-probable.txt`,
`cuts-candidate.txt`, `sheets/sheet_NN.png`, `motion-yavg.txt`, `manifest.json`, `seg.wav`,
`transcript.{txt,json}`, `prosody.{txt,json}`. A research post is marked as its handle's
winner in the ledger.

**Then look.** Open every contact sheet and verify every cut, candidates included: a
splice between two takes of the same setup barely moves the histogram and can score under
0.08. Read times off a sheet with the formula in `manifest.json`: `t = ((sheet - 1) *
cells_per_sheet + (cell - 1)) / sheet_fps`. Watch for a slow push-in that looks static in
stills, for a camera that moves, and for outfit or room changes between shots.

**The transcript** (Whisper, two passes) is the truth of what was said. Whisper mishears
brand names and homophones: cross-check odd words against the sheets. The filler list is a
word match: "like" and "so" are usually real words. A run of repeated words stamped at the
same instant at the end is a known hallucination; the script drops zero-length tokens.
The pace (`prosody.txt`: wpm, articulation, silence, the longest pause, the pause list)
becomes the limits of a close copy.

## 3. Watch — `watch.sh`, Supagen, about a cent

The six-section report of the `video-watching-layer` template (Gemini): 1 verbatim
transcript · 2 delivery · 3 shot list · 4 physical details · 5 audio · 6 on-screen text.
It writes `analysis.md`. It runs on Supagen, set up just in time: the read of a recreation
idea is the first moment the workspace needs Supagen when no plan is locked yet. Run
`scripts/supagen.py check --reading`; when it fails, record the intent
(`scripts/supagen.py intent read:<key>`) and run the `supagen-setup` skill (it creates only
`video-watching-layer`). The run costs about $0.01: cheap enough that you need no approval,
but say what it cost.

**A second opinion, not the truth.** Where it disagrees with the measured cuts, the
measurement wins; say so. Two failures to check: captions reported as speech (a "sentence"
spanning many seconds, or section 1 equal to section 6; Whisper decides), and a slow
push-in called "static".

## 4. Reconcile — `breakdown.md`, no script

Write it yourself from the three sources. **Precedence:** the measured frames win on the
cuts; Whisper wins on what was said; the report (and your own read of the sheets) wins on
the description. Never resolve a conflict silently: write down that they disagreed and
which you took. It holds: every shot with its exact in and out times and its framing and
camera; the subject, the hands, the gaze; the setting; the dialogue verbatim with the pace;
the audio; the on-screen text, inventoried (overlays and text physically in the scene,
separately).

## 5. Classify — `reading.json`

The reading in the shape of `docs/reading.example.json`. Map the reference onto the brain
(`brain/VIDEO-ANATOMY.md`, `brain/video-patterns.json`; `reading.py recipes` lists the ids),
never outside it:

- `source` (copy `source.json`, add the URL and views), `measured` (duration, the cuts you
  believe, the shots with framing and camera, the speech pace, the overlays with times),
  `classification` (lane, filming format, the hook: one of the twelve jobs with its channel
  and fill, the spoken and overlay words verbatim; the recipe; the beats with their roles,
  real times, shots, words and action; the product's role and timing; the conflicts),
  `limits` (the length, the pace, the tolerances: 0.25 s and 15 %), `limitations`.
- **A fill is the reference's words, not ours.** "Seven years", a result, a credential or a
  quote in the reference is recorded as what it said; it is never a fill for the handle's
  video (`rule.no_invented_fill`).
- **A reaction opener** is hook channel `reaction`. Propose its range to the reaction
  library (`scripts/planning/reactions.py add`, status `proposed`), so `video-plan` can pick
  it as the `reaction_reference`.
- **A clip that fits none of the eight recipes:** `fit: local_candidate`, with an id
  `local:<slug>:<id>`, its beats and why no recipe fits; then `reading.py candidate` adds it
  to the app's overlay (`apps/<slug>/niche/video/patterns.json`) as a candidate. A video
  planned on it is an experiment. It is never written into `brain/`: one video never makes
  a recipe.

Run `reading.py check` until it says ok. It writes `reading.check.json`, which the Atlas
reads: the Reference stage shows done only for the reading on disk now.

## Finish

Report in five lines: the reference and its range, the cuts you believe, the hook job and
the recipe (or the local candidate), the pace, and what the report and the measurement
disagreed on. Give the Atlas link of the video post (its Reference stage). Then run
`video-fit` if the handle has no section for this video type, else `video-plan` with the
reading as its source.
