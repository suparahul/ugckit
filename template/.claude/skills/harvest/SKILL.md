---
name: harvest
description: Stage R3 — the shallow pass. Metrics, cover frames and the verbatim on-screen hook off every cover, for every handle of every app. Breadth first — the top three handles of every app, then the Atlas shows the first app comparison, then the rest in the background. About two cents an account.
---

# Stage R3 — harvest

    scripts/harvest.sh <project> --first [N]        # pass 1: the top N handles of every app (3)
    scripts/harvest.sh <project> --rest             # pass 2: every other handle of every app
    scripts/harvest.sh <project> <app> --all        # one app's whole network
    scripts/harvest.sh <project> <app> <handle>     # one account

`maxItems` (the last argument) defaults to 50 posts. One account at a time, one app
after another.

## Only the creators the user checked

The harvest takes only the handles the user confirmed in the `network` skill's check
(`scripts/state.py checked`). An unchecked handle is skipped with a note, and the passes
print how many wait: run `scripts/state.py to-check <project>` and do the check first. A
creator already harvested under another app is copied from that app's folder, at no cost.

## Breadth first

The user's first real look at the research is the Atlas with one cluster per app, side by
side. Harvesting every handle of every app before it shows them makes them wait for the
whole stage. (The Atlas itself has run since setup, on the tracker.) So R3 runs in two passes:

1. **Pass 1, `--first`**: the top three handles of each app (the app's own account first,
   then the best post in `candidates.tsv`), at the full 50 posts. When it ends, every app
   has a cluster: **re-index the Atlas** (`scripts/atlas.sh --index`; start it with the
   `atlas` skill if it is not running) and give the user the links. This is the first
   app comparison.
2. **Pass 2, `--rest`**: every handle pass 1 did not take, at the same 50 posts. Start it
   in the background right after the Atlas is up, and tell the user it runs. When it
   ends, `scripts/atlas.sh --index` refreshes the open Atlas; say what was added.

Both passes use the same `maxItems`, so no account is paid for twice, and pass 2 skips
everything pass 1 harvested. An app with three handles or fewer is done after pass 1.

## Before you run it

State the bill for both passes in one message: accounts × maxItems × $0.00045, so 20
accounts at 50 posts is about $0.45. Say how many accounts are in pass 1 and how many in
pass 2. Get one approval for the number of accounts, not for each pass or account.

Each pass is a long serial job — twenty accounts is twenty Monid calls plus a few hundred
image downloads and a headless read per twelve covers. **Start it in the background** and
wait for the notification. Do not run two copies to go faster, and do not start pass 2
before pass 1 has ended; see rule 13.

## What it produces, per handle, in `research/<project>/<app>/<handle>/`

    posts.json     the raw scrape — the only copy you will get at this price
    index.tsv      rank, views, likes, comments, shares, bookmarks, date, video|photo, caption
    covers/NNN.jpg the cover frame of every post, rank 1 = newest = 001.jpg
                   (or the video's first frame, when the cover CDN is blocked here)
    hooks-NN.md    a batch of twelve covers, read and transcribed
    HOOKS.md       the account's hook bank, rebuilt from the batches

The covers are downloaded in the same run as the metrics on purpose — those URLs expire
(rule 12). If a later stage needs an image that is not on disk, the account has to be
paid for again.

## The hook bank is the point

Everything else is arithmetic; the hook bank is the corpus. Each batch is read by a
separate headless Haiku session so that hundreds of covers never touch this conversation.
The transcription rule it is given, and the one you must hold it to: **verbatim.**
Original spelling, capitalisation, typos and emoji. A tidied hook is a useless hook —
the misspellings are frequently what the post is.

Batches are skipped when `hooks-NN.md` already exists, so a killed run resumes exactly
where it stopped.

## No `claude` CLI? Then you read the covers

The headless sessions are a convenience that keeps 50 images an account out of your
context. They are not the only way. When the script says `claude CLI not found`, the
work is yours, and it is not optional — a harvest without hooks is metrics with nothing
to learn from:

1. Open `<handle>/hooks.todo`. It holds one block per missing batch: the twelve cover
   files and the exact instructions, the same ones the headless session would get.
2. For each block, look at the twelve covers with your own image reading, and write the
   `hooks-NN.md` it names — one table, verbatim hooks, the `## Observations` paragraph.
   One batch at a time; do not load an account's fifty covers at once.
3. Re-run the same `harvest.sh` command. It rebuilds `HOOKS.md` from the batches and
   clears the todo. Then run the `atlas` skill as usual.

If a Claude Code user wants the cheaper path later, `npm install -g @anthropic-ai/claude-code`
puts `claude` on PATH and the script goes back to headless batches.

## Then actually look

Open two or three `HOOKS.md` files and read them. You are looking for the shape the
account repeats, and for covers that recur — a reposted winner is the single strongest
signal an account gives you about what it thinks worked.

## Finish

After pass 1: `scripts/state.py set <project> harvest running "pass 1 done"`, report the
accounts harvested per app and the computed spend, and run the `atlas` skill. This is
the first moment there is something to look at. Then start pass 2.

After pass 2:

    scripts/state.py set <project> harvest done

Report: accounts harvested, posts indexed, covers on disk, computed spend, and the top
three accounts by total views. Re-index the Atlas (`scripts/atlas.sh --index`), then
continue with `scripts/deepen.sh <project> <app> --rank`, one app at a time.
