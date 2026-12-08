---
name: teardown
description: Stage R5 — one thirteen-heading teardown per app, then pick the single best video post worth recreating (a video row of the plan recreates it, through reference-read). No script for the writing; pure synthesis.
---

# Stage R5 — teardown

No script for the document. You write `research/<project>/<app>/TEARDOWN.md` yourself,
one per app in the ledger, from what R1–R4 collected for that app. There is a script for
the handoff at the end. The cross-app learnings are a later stage, not this one — this
stage describes one app at a time, so that two teardowns can be read against each other.

When you start an app's teardown, send the open Atlas to the app's page:
`scripts/atlas.sh --open "/brand/<app>"`. Its thirteen headings fill as you write
`TEARDOWN.md`.

## The thirteen headings

Fixed, in this order, every time. They are fixed so that two teardowns can be read
against each other — a heading with nothing under it says "we did not find this", which
is itself a finding. Do not add, drop or reorder them.

1. **The app** — what it does, who for, and whatever store numbers you have.
2. **Account architecture** — the network's shape in a paragraph, then the tiers: brand
   account, persona accounts, rented creators. Handle-naming conventions give the game away.
3. **Launch cadence and lifecycle** — a row per account: posts, active window, best post,
   alive or dead. Then the kill rule you can read off it.
4. **Format portfolio** — every format tried, who uses it, its best post, and a verdict.
5. **Hook patterns** — the reusable structures, quoted verbatim, with view counts as
   evidence. This is the section `video-plan` will actually use for a hook.
6. **Product insertion** — where the app appears in the creative and in the caption,
   quoted verbatim. Including "it does not" where that is the answer.
7. **Conversion strategy** — the whole path from view to install: bio link, pinned
   comment, comment-keyword triggers, forced engagement, caption SEO.
8. **Engagement strategy** — per account, the like/comment/share/save split and what it
   reveals. A high save rate and a low comment rate is a different machine to the reverse.
9. **Topic and niche selection** — which niche each account locked itself into.
10. **Experiments they ran, and the results** — the A/B comparisons already sitting in the
    data: the same hook first-person and third-person, a repost's decay, a format switch.
11. **What transfers to our own app** — numbered, and end with a one-line recipe.
12. **What we still don't know** — the gaps. Be specific and do not paper over them.
13. **Method and cost** — which stages ran, over how many accounts, and the computed spend.

Open with a short block before heading 1: date, evidence (accounts, posts, spend), the
working files, and a sample caveat saying plainly what the scrape did and did not cover.

## Sourcing

`NOTES.md`, `<app>/NETWORK.md`, the ledger (`scripts/state.py handles <project> <app>`), every `HOOKS.md`,
`index.tsv`, `promo.tsv` (the promotional posts, and how each was found), the media in
`<handle>/<post-id>/`, and every deep-dive `notes.md`. A creator marked `bar below` in
the ledger has only its 10 popular posts: count it in the network, not in the analysis.

**Every number is quoted from a file, and every hook is quoted verbatim.** If you cannot
point at where a claim came from, it belongs under heading 12, not stated as fact. Round
nothing to make a point land better. Where the sample is thin — one account, five posts —
say the sample is thin in the sentence that makes the claim, not only in the caveat.

## Then pick the winner

The last job of this stage is to choose the single post most worth recreating. Choose on
views first, then on whether it is recreatable: a post whose whole effect is a face and a
phone is worth recreating; one that turns on a specific person's following is not. Say
which you picked and why in one sentence.

It is not made at once. When the user's plan has a video row for it (`production/PLAN.md`,
the `plan` skill, "A video row"), the row's `Source` is this post and `Recreate` is `close`
or `structure`; the `reference-read` skill reads it (`scripts/reference/read.sh <slug>
research/<project>/<app>/<handle>/<post-id>`, which also marks it the handle's winner in
the ledger), and video planning and the character pipeline make it. Without a plan yet,
say the pick in the report and stop.

**If the best post is a slideshow, it cannot be read:** there is no video to measure
(`read.sh` refuses a photo post). Pick the best *video* post instead, or plan the video
from this teardown with no `Recreate`: `video-plan` reads the teardown as evidence.

## Finish

    scripts/state.py set <project> teardown done

Report, per app, the thirteen headings' one-line findings; then the total computed spend
for the whole research phase, and the post you picked. Then run the `atlas` skill:
`scripts/atlas.sh` puts the whole network on screen at http://localhost:3210, and that is
how the user should see what was found — not as a list in the chat. If heading 1 gave you
App Store numbers with a source, write them to `research/<project>/<app>/app.json` first so
the app's page shows them.
