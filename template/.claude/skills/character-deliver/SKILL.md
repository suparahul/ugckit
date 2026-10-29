---
name: character-deliver
description: P6 of the character pipeline, gate C — show the user the assembled file, record their decision with their words in approval.json, and copy the approved export to pipeline/character/<video>/final/. The pipeline ends at the finished file; nothing is posted. Free.
---

# P6 — deliver (gate C)

**Nothing is handed over without the user's approval, in their words.**

## 1. Show the user the file

The assembled file `pipeline/character/<video>/assembly/<video>.mp4`, its contact sheet,
and the checks of `assembly/assembly.json`. On the first real use case, both exports: the
default and `<video>-grain.mp4`; the user picks one (the grain test). Walk the final
checklist with them: the face, the outfit and the set hold across every segment; the
voice and the room agree across every join; no join inside a sentence; the app's strings
are real and readable; the captions match the frozen script and the house style; the
overlays are the plan's words at the plan's times, readable and clear of the app and the
captions; each supplied clip is the approved one.

## 2. Record their decision

    scripts/character/review.py final <video> --decision approve --words "<the user's words>" [--export grain]
    scripts/character/review.py final <video> --decision regenerate --segment <n> --words "<the user's words>"
    scripts/character/review.py final <video> --decision reject --words "<the user's words>"

When the user decided in the Atlas (Approve the cut, or Send back, on the post page):

    scripts/character/review.py final <video> --from-atlas

It reads the last `cut.approve` or `cut.sendback` line, refuses when the assembled file
changed after the click (its sha256), and takes the export the user chose. Then run
`deliver.sh`; the file shows on the post page for the posting approval. A send-back that
names a segment (**Regenerate segment** in the Atlas) records "regenerate segment <n>" with
its computed cost: that is the user's yes to one more run of that segment; generate it
(`character-generate`), then gate B again. `review.py pending <video>` lists every click not
recorded yet.

For a v2 plan an approval is refused when the file was assembled from another revision
of the plan, when the overlays are not the plan's, or when a supplied file changed
(`assembly.json`): assemble again, or take the problem back to P1 or to planning. A failed
overlay check (readable, clear, read back) is a warning: the user may approve over it, and
gate_c_final records `accepted_failures` with their words (`--accept-fail overlays`; the
Atlas "Approve anyway" with a note).

A regenerate goes back to that segment alone: `character-generate` (a paid run, with its
own yes), `character-review`, then P4 and P5 again. A reject stops the video; say why in
the notes (`scripts/character/state.py note <video> "<why>"`).

## 3. Deliver

    scripts/character/deliver.sh <video>

It refuses unless gate C is approved with the user's words, and refuses an assembly made
after gate C. It copies the export the user chose to `final/<video>.mp4` and writes
`final/delivery.json` (the file, its checksum, the user's words, the segments, the
computed spend), and marks P6 done.

**Hand it over with an honest summary.** Be straight: what was asked and what the file
is; what worked, with the measurement that proves it (the cut times against the plan in
ms, the pitch spread in semitones, the transcript against the frozen script, the OCR of
each hero string); what did not, with the timestamp where it shows; the computed spend
(`scripts/character/state.py show <video>`); and what you would change next, and which
step owns it (`video-script` for a word, `character-shots` for a framing or a prompt, gate
B for a take). Never call something good because the numbers passed; if you did not look
at it, say so. For a recreation, also say how close the cut is to the reference
(`REVIEW.md` § The reference).

A file over about 25 MB: send a preview beside the master's path:

    ffmpeg -y -i <final> -vf scale=540:-2 -c:v libx264 -crf 24 -preset slow \
      -c:a aac -b:a 128k <preview>

**The pipeline ends here.** Posting, sound choice and the caption text of the post are
outside it. The Atlas takes the file from `final/` as it is: the user approves it for
posting there (the approval names this `sha256`), and the `post` skill sends it ("A video
post"). Deliver again only with a changed file in mind: a new checksum makes that approval
stale, and the file is not sent until the user approves it again.
