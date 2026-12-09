---
name: teardown
description: Stage R4, the one step after the harvest — per app, read the top promotional posts across all its harvested creators (the video frames or the slides, and the verbatim on-screen hooks) into notes.md and TOP-POSTS.md, then write the thirteen-heading TEARDOWN.md from that read and pick the single best video post worth recreating. The user may name creators to include; by default the top posts decide. Costs no Monid.
---

# Stage R4 — teardown

    scripts/teardown.sh <project> [app] [--top N] [--with handle[,handle...]]

One step per app: the read, then the writing. The cross-app learnings are a later stage,
not this one — this stage describes one app at a time, so that two teardowns can be read
against each other.

## 1. The read

`teardown.sh` takes, per app, the top N promotional posts (default 10) across **all** the
app's harvested creators, by views. A post counts when it is in a creator's `promo.tsv`
and clears the read bar itself: at least 10k views or 100 likes (`READ_VIEWS`, `READ_LIKES`). This is lower than the creator bar of the harvest (10k views or 1k likes). A
creator marked `bar below` has only its 10 popular posts and is not read.

**The user may name creators; it is optional.** Do not stop to ask. After the harvest
report, say that the read takes the top posts of each app, and that they can name
creators to include. When they name some, pass `--with`: each one's top 3 posts join the
read. Without an answer, run with the default.

The harvest already downloaded the media of every promotional post into
`<handle>/<post-id>/`: `video.mp4`, or `slide-NN.jpg` per slide. The script fetches
nothing; a post with no media on disk is skipped with a note (re-run `harvest.sh` for that
creator, in the same week: the urls expire, rule 12).

- a **video post** → 4x4 contact sheets at 1 fps, then `notes.md`
- a **photo post** → `notes.md` from the slides
- `notes.md`: the post; the **hook**, the on-screen text of the first frame or slide,
  verbatim; every other piece of on-screen text, verbatim; the structure beat by beat (and
  where the app comes in); the visual style; why it worked
- `<app>/TOP-POSTS.md`: one row a post read, biggest first — creator, post, kind, views,
  likes, the verbatim hook from its `notes.md`, the path to the notes

**Verbatim** means the original spelling, capitalisation, typos and emoji. A tidied hook
is a useless hook. The contact sheets are deleted once `notes.md` exists; the mp4 and the
slides stay. A `notes.md` on disk is not read again, so a re-run only does what is left.

It is one headless read a post. For more than a few posts, **start it in the background**
and wait for the notification. Before it runs, send the open Atlas to the posts with their
media on disk: `scripts/atlas.sh --open "/posts?app=<project>&media=1"`. Each `notes.md`
shows on its post as it lands.

Without a `claude` CLI on PATH the script leaves `<post-id>/notes.todo` beside the sheets
or slides instead of `notes.md`. That is your job, not a blocker: read the frames
yourself, write `notes.md` to the sections the todo gives, then re-run the same command —
it deletes the sheets and the todo, and fills the hooks into `TOP-POSTS.md`.

**Photo posts are not a footnote.** Read rule 10. A photo post has no video, TikTok hands
you a `video.url` for it anyway, and what is behind that URL is the sound. The largest post
in the reference corpus — 41.8M views — is a photo post, and so are several of the next
biggest. If an app's best promotional posts are slideshows, that is the finding.

**Then actually look.** Read every `notes.md` and open the contact sheets or slides of the
biggest posts yourself before you write. A summary you have not checked is where invented
detail gets in. Where a hook in `notes.md` disagrees with the cover (`covers/NNN.jpg`), the
frames win — the cover is one moment, the video is all of them.

## 2. The writing

You write `research/<project>/<app>/TEARDOWN.md` yourself, one per app in the ledger. When
you start an app's teardown, send the open Atlas to the app's page:
`scripts/atlas.sh --open "/brand/<app>"`. Its thirteen headings fill as you write.

### The thirteen headings

Fixed, in this order, every time. They are fixed so that two teardowns can be read
against each other — a heading with nothing under it says "we did not find this", which
is itself a finding. Do not add, drop or reorder them.

1. **The app** — what it does, who for, and whatever store numbers you have.
2. **Account architecture** — the network's shape in a paragraph, then the tiers: brand
   account, persona accounts, rented creators. Handle-naming conventions give the game away.
3. **Launch cadence and lifecycle** — a row per account: posts, active window, best post,
   alive or dead. Then the kill rule you can read off it.
4. **Format portfolio** — every format tried, who uses it, its best post, and a verdict.
5. **Hook patterns** — the reusable structures, quoted verbatim from `TOP-POSTS.md` and
   the `notes.md`, with view counts as evidence. This is the section `video-plan` will
   actually use for a hook.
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
13. **Method and cost** — which stages ran, over how many accounts and posts read, and the
    computed spend.

Open with a short block before heading 1: date, evidence (accounts, posts, posts read,
spend), the working files, and a sample caveat saying plainly what the scrape and the read
did and did not cover.

### Sourcing

`NOTES.md`, `<app>/NETWORK.md`, the ledger (`scripts/state.py handles <project> <app>`),
`<app>/TOP-POSTS.md`, every `notes.md`, and per creator `index.tsv`, `promo.tsv` (the
promotional posts, and how each was found), `covers/` and the media in
`<handle>/<post-id>/`. A creator marked `bar below` counts in the network, not in the
analysis.

**Every number is quoted from a file, and every hook is quoted verbatim.** If you cannot
point at where a claim came from, it belongs under heading 12, not stated as fact. Round
nothing to make a point land better. Where the sample is thin — one account, five posts —
say the sample is thin in the sentence that makes the claim, not only in the caveat.

## 3. Pick the winner

The last job of the stage is to choose the single post most worth recreating, from the
posts read. Choose on views first, then on whether it is recreatable: a post whose whole
effect is a face and a phone is worth recreating; one that turns on a specific person's
following is not. Say which you picked and why in one sentence.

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

Report, per app: the posts read (how many were slideshows), the thirteen headings'
one-line findings, and the post you picked; then the total computed spend for the whole
research phase. Then run the `atlas` skill: `scripts/atlas.sh` puts the whole network on
screen at http://localhost:3210, and that is how the user should see what was found — not
as a list in the chat. If heading 1 gave you App Store numbers with a source, write them to
`research/<project>/<app>/app.json` first so the app's page shows them.
