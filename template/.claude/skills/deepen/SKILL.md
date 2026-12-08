---
name: deepen
description: Stage R4 — going deeper on the creators the user picks after the harvest, in the Atlas or in chat. The harvest already downloaded every promotional post; this reads the top ones frame by frame into notes.md (the verbatim text, the beats, the style, why it worked). Costs no Monid.
---

# Stage R4 — deepen

    scripts/deepen.sh <project> <app> <handle>[,handle...] [topN=3]   the creators the user picked
    scripts/deepen.sh <project> <app> --deep [topN=3]                 every creator marked deep

## The user picks, not a ranking

After the harvest the user sees each app's network in the Atlas: every creator, its
numbers, its promotional posts with their video or slides. Ask which creators to go
deeper on, and take their answer as it is. You can suggest the creators with the biggest
promotional posts, but the choice is theirs. `deepen.sh` marks each one `deep` in the
ledger.

A creator below the bar has nothing to read: only its 10 popular posts were pulled.

Before you run it, send the open Atlas to the posts with their media on disk:

    scripts/atlas.sh --open "/posts?app=<project>&brand=<app>&media=1"

Each `notes.md` appears on its post as it lands.

## What it does, per creator

It takes the creator's top N promotional posts by views (`promo.tsv`; for a creator from
the older harvest, its top N posts). The harvest already downloaded their media into
`<handle>/<post-id>/`: `video.mp4`, or `slide-NN.jpg` per slide. A post whose media is
missing is pulled now (the same code as the harvest, `scripts/lib/post-media.sh`); the
urls expire (rule 12), so do this in the same week as the harvest.

- a **video post** → 4x4 contact sheets at 1 fps, then `notes.md`
- a **photo post** → `notes.md` from the slides
- `notes.md`: the post, the verbatim on-screen text, the structure beat by beat (and where
  the app comes in), the visual style, and why it worked

The contact sheets are deleted once `notes.md` exists. The mp4 and the slides stay.

Without a `claude` CLI on PATH the script leaves `<post-id>/notes.todo` beside the
sheets or slides instead of `notes.md`. That is your job, not a blocker: read the frames
yourself, write `notes.md` to the sections the todo gives, then re-run `deepen.sh` — it
deletes the sheets and the todo once `notes.md` exists.

## Photo posts are not a footnote

Read rule 10 before you touch this stage. A photo post has no video, TikTok hands you a
`video.url` for it anyway, and what is behind that URL is the sound. The largest post in
the reference corpus — 41.8M views — is a photo post, and so are several of the next
biggest. If a creator's best promotional posts are slideshows, that is the finding, not
an obstacle.

## Then actually look

Read every `notes.md` and open the contact sheets of the biggest post yourself. You are
about to write a teardown from these; a summary you have not checked is where invented
detail gets in.

Where `HOOKS.md` exists (`scripts/hooks.sh`), check each `notes.md` against it: does the
hook in `notes.md` match the hook the cover showed? Where they disagree, the frames win —
the cover is one moment, the video is all of them.

## Finish

    scripts/state.py set <project> deepen done

Report: creators deepened, posts read, how many were slideshows, and any download that
failed verification. Then run the `teardown` skill.
