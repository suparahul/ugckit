---
name: niche-read
description: Phase 4, the read — every slide, contact sheet and transcript of a batch read from disk, the batch file written, then the second source of the user's findings beside the brain, marked "niche". One counting script; the judging is yours. No cost.
---

# Phase 4 — the read (niche-read)

    scripts/niche-stats.py <slug> <date>        the batch table, the medians, the spread, the handles with 2+ posts
    scripts/niche-stats.py <slug> --searches    the same counts over the search files: TikTok's Photo tab and
                                                general search pages, and Instagram's hashtag pages when they ran

The search files read here are the ones `niche-search` wrote: `searches/photo.*` (the
slideshows), `searches/general.*` (recent videos, most likes first), and, only if the user
said yes to Instagram, `instagram/searches/hashtag.*`. Instagram's numbers are likes,
comments and, on reels, views: never compare its likes with TikTok's saves; say which
platform a number is from.

The script counts. You judge, guided by the brain: read `brain/learnings-slideshows.md`
(the format definitions, the hook shapes, "Finding Ideas & Vetting Formats") before the
first slide, and `brain/SLIDESHOW-ANATOMY.md` for the columns. No roll-up script decides
which format is kept; you do, and you say why.

## 1. Read every post from disk

One post at a time, under `apps/<slug>/niche/batches/<date>/<handle>/<postId>/`: every
`slide-NN.jpg` in order with your own image reading, or every `sheet-N.jpg` and the
`transcript.txt` for a video; then `comments.json`. Do not load a whole batch of
slides at once. Transcribe the on-image text **verbatim**: original spelling,
capitalisation, typos, emoji.

A video whose sheets show one face reacting without speech (surprise, regret, disbelief, a
jaw drop) is a reaction a later reaction hook can use: add the range to the reaction
library, `scripts/planning/reactions.py add <post dir> <start_s> <end_s> --tags ...`, then
`describe` it with what you saw and `fill` it. It goes in as `proposed`; free.

## 1b. Drop the off-niche posts

A post that is not about the niche (another animal, the creator's life, a fan-art meme,
a clinic scene with no subject of the niche) is clutter on the niche page. While you
read, note each one with a short reason; then drop them all, before the counting:

    scripts/niche-raw.py drop apps/<slug>/niche/batches/<date> <id> "<reason>" [<id> "<reason>" ...]

It deletes the post's folder (slides, cover, sheets, transcript, comments), takes it out
of `posts.raw.json` and lists it in `dropped.tsv`, so a second fetch neither reads nor
merges it again. The paid fetch files (`<handle>.profile.raw.json`) stay as they are: they
are the record of what was bought. A post link in `LINKS.md` whose post was dropped
loses its row; a handle row stays while the handle has a post on the niche. Every batch
does this, a hand-in or the weekly refresh. Say the count dropped, by handle, in
`BATCH.md` § Method and cost.

## 2. Write `batches/<date>/BATCH.md`

Every batch writes it, a hand-in or the weekly refresh: it is the third file the Atlas
niche page reads, beside `LINKS.md` and `posts.raw.json`, and a batch without it shows
as "not read yet". The page reads the first table in the file as the post table, by
column position: keep the script's fourteen columns first and in order (`Handle` as
`@handle`, `Post id`, …, `Sound`, `Kind`). Tags of your own (format, topic, angle,
hook, hit) go in more columns after `Kind`, never before it. No other table comes
before the post table.

The shape of the reference batch file, in this order:

1. `# <N> posts <the user> found while scrolling, pulled with Monid on <date>` and two
   lines: what the batch is, where the files are.
2. `## Method and cost` — the calls made and the computed spend (from the fetch report).
3. `## The table` — paste the script's table (it is in the batch file's column order,
   with `Kind` last), then the one-line summary under it.
4. `## Captions, hashtags, bios` — the script's second table.
5. `## Per-post notes (slides read from disk)` — `### <n>. @<handle> — "<hook>" — <views>
   views, <slides> slides` per post: the hook shape named by the brain's list, the
   slide-by-slide text verbatim, the structure, the visual style (image origin, subject,
   text density, text position), where the product sits if any, the last-slide ask, the
   sound, and a `Pattern:` line naming the format. A video post gets the same headings
   with the transcript quoted and the beats by timestamp.
6. `## Videos` — the video posts together: the formats seen, the hooks, the view counts.
7. `## What the comments show about promotion` — "what app is this" questions, the
   creator's answers, the sponsored disclosures, quoted.

## 3. Write the findings, the second source: `niche`

Three files under `apps/<slug>/niche/`, the brain's shape. `apps-learnings` created
them with the `competitor apps` sections and rows; you append. Every section and row
is marked **`niche`**.

- **`learnings.md`**: a dated section `## <date> — From the niche: <N> posts read slide
  by slide`. First paragraph `Source: niche — batch <date>, <N> slideshows, <M> videos,
  <H> handles`. Then bold-led blocks with bullets: the hook patterns seen (with view
  counts), slide counts, text density and saves/view, sound, visual patterns, the last
  slide, the engagement ratios, who posts (persona, theme page, brand, ambassador), what
  the app accounts do with the app, **what the videos teach** in its own block, and a
  last block **Confirms** …: what confirms the brain, what contradicts it, what is new.
  Where the niche and the competitor apps disagree, say so in one line and leave the
  decision to `app-fit`.
- **`anatomy.md`**: one row per post read under `## Post table`, the anatomy's columns
  exactly, then `Source` = `niche` and `Kind` = `slideshow` | `video`. A value the niche
  adds goes into that parameter's value table with `Seen in: <niche> (niche)`.
- **`architecture.md`**: one row per account behind the posts under `## Account table`,
  the architecture's columns, `Source` = `niche`.

Nothing is written into `brain/`. Every number comes from the table, every quote from a
slide.

## 4. Second round?

Ask once: another recipe round, more hand-ins, or enough for now. A second batch on
another date is a second folder and a second dated section.

**A video worth recreating.** When a video post of the batch is worth your own version
(its hook and structure fit a handle), say so in the batch file with its key; the user may
add a video row for it to the plan, with the post in `Source` and `Recreate` filled (the
`plan` skill, "A video row"). It is then read by `reference-read`. Nothing is read or
planned from here.

## Finish

    scripts/state.py set <slug> niche done

Rebuild the index (`cd atlas && npm run index`). If `apps/<slug>/niche/CLEANUP.md` exists,
run the `niche-curate` skill now, without asking, on the new posts (a weekly refresh
too): they are marked by the user's cleanup rules. Check that the batch folder holds
`LINKS.md`, `posts.raw.json` and `BATCH.md`, and that the niche page (http://localhost:3210/app/<slug>/niche) shows the batch's posts and
none of the dropped ones.
Report the batch file, the three findings files with their row counts, and the two or
three findings the strategy will use (the format that repeats across handles, the
density-to-saves rule, the app slot the app accounts use). Stage 3 is filled when one
batch is read and the trio exists. Open http://localhost:3210/app/<slug>/niche. Then
run the `account-architecture` skill.
