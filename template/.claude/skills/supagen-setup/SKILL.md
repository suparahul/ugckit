---
name: supagen-setup
description: Just-in-time Supagen setup for video generation — connect the MCP server, take the workspace id and the key, create only the templates a locked video plan needs, activate them and record them, so nothing in Supagen is missing or half set up when generation starts. Runs after video-lock (or for the user's quick generation test), never in setup. Free; no generation.
---

# Supagen, just in time

Setup never asks for Supagen. It is needed only to generate video, so this skill runs at
one of these moments, and no other:

- **A video in the content plan was locked.** `video-lock` has written
  `pipeline/character/<video>/plan.json`. This is the trigger for a character video. A
  video arm in `account-architecture` or `app-fit`, or a video row in `PLAN.md`, is not:
  only the locked plan counts. (`video-fit` has already told the user, in one line, that
  videos need Supagen and that it is set up after the lock.)
- **The user asked only for a quick test of generating a video** (the `setup` skill
  recorded `scripts/supagen.py intent quick-test`).
- **Before the first generation of any video**, as a check: `scripts/supagen.py check`
  fails (step 6). Run the steps it names, nothing more.

Record the intent first, so `doctor.py` checks Supagen from now on:

    scripts/supagen.py intent plan:<video>            # after video-lock
    # quick-test was recorded by setup

Say what is about to happen, in one line: "Videos are generated on Supagen. Setting it
up takes about five minutes: one browser approval, one key, the video packages and the
templates this video needs. Nothing is generated and nothing costs money." Then work through it in order and
stop at the first thing that fails.

**Already connected?** Run `scripts/supagen.py status`. With status `done`, skip steps 1
to 3 and go to step 4: a new video may need a template the last one did not.

## 1. MCP — first, because it hands you the workspace id

    scripts/supagen.py mcp

It writes the server into `.mcp.json` (Claude Code) and `.cursor/mcp.json` (Cursor),
keeping any other server in them. **Then the user restarts the agent once**: a client
reads its MCP config only at start. Say so, and say that the conversation continues
after the restart.

**Work out where you are running first, then give only the steps for that.** The user
may be in a terminal, or in a desktop app with no terminal at all. Do not read them a
list of four options.

The facts, so you do not get them wrong:

- The server is **`https://mcp.supagen.dev/mcp`, Streamable HTTP, OAuth 2.1**.
- There is **no npm package and no token to paste.** Any instruction mentioning
  `npx @supagen/mcp`, or an API key in a header, is wrong.
- **Registered is not connected.** The browser approval is the user's.

### You cannot do the approval

It is a browser login as the user. You have no browser. What you *can* do is make the
client ask for it: **call `ping`.** If the connection is not approved, that call fails,
and the client itself shows a login or Authenticate button. Use that. Call `ping`
first, then tell them what they should now be seeing.

### Where they click

- **Claude Code** — after the restart, type `/mcp`, select supagen, choose Authenticate.
  The browser opens; approve; return to the terminal.
- **Cursor** — reload the window. The browser opens on first use.
- **Codex** — add to `~/.codex/config.toml`, one step at a time:

      [mcp_servers.supagen]
      url = "https://mcp.supagen.dev/mcp"

  Check `codex mcp --help` first: some versions add a server through that subcommand,
  and a stdio-only version bridges it with `command = "npx"` and
  `args = ["-y", "mcp-remote", "https://mcp.supagen.dev/mcp"]`. Restart, approve.
- **A desktop app with no project folder** (Claude desktop, and similar) — Settings →
  Connectors → Add custom connector → paste `https://mcp.supagen.dev/mcp` → save →
  Connect → approve in the browser.
- **Anything else** — give them the server URL and the transport above and tell them to
  look for Connectors, MCP or Integrations in settings.

### Then prove it, and take the workspace id

Call `ping`, then `list_workspaces`. If `list_workspaces` returns their workspace, MCP
is connected. **Write the workspace id yourself** — it is not a secret and the user
should never be sent to find it in a web address:

    ./ugckit workspace <id>

If they have more than one workspace, show the names and ask which. If the supagen tools
are not available to you at all, the client was started before the config existed — ask
them to restart it. Do not guess: `doctor.py` can see the config file but cannot see
whether the login happened.

MCP manages templates only. Generation goes over curl (AGENTS.md rule 2), which is why
`SUPAGEN_API_KEY` is still needed after MCP works.

## 2. The key

    ./ugckit key supagen

The rules of the `setup` skill's step 2 apply word for word: give them exactly that
command; you cannot run it yourself; never ask for the key in the chat; wait until they
say they are done. Where the key is: it is shown during Supagen onboarding; afterwards,
dashboard left menu → **Developer** → **API keys**. (Not under Settings.)

## 3. The video packages, then prove the connection, and record it

    .venv/bin/pip install -q -r requirements-video.txt

faster-whisper, opencv, numpy and scipy: the transcripts, the QC and the compositing.
`install.sh` leaves them out so setup is fast. Free; a minute or two, once (already there
when a niche video was transcribed). Then:

    scripts/doctor.py
    scripts/supagen.py done

`doctor.py` now runs its video section: the video packages, the key and the workspace id
are set, the key is accepted (a live call), the MCP config is there. `supagen.py done` refuses while the
key or the workspace id is missing.

## 4. The templates this video needs — and only those

    scripts/supagen.py need <video>                         # a character video
    scripts/supagen.py need --recreation [--watch] [--continuation]   # the recreation path, the quick test

It prints the templates, the version each must have active and why it is needed, read
from the storyboard's shots when they exist, else from the locked plan: `ugc-character`
for the generated segments, and the motion-copy route's template for each motion-copy
reaction (the default route's, `ugc-character-face-kling-motion`, until a shot names
another). The recreation path needs `ugc-recreation`, `video-watching-layer` with a
reference video (`--watch`), and `ugc-continuation` only for a piece longer than the
model's cap. **Create nothing else**: of the nine templates in the two desired-state files
(`scripts/templates.json`, `scripts/character/templates.json`), the ones a plan does not
use are not created.

**For the recreation path only, ask which model first** (a character video has its model
in its template version). All three are text-to-video; they differ in length, price and
quality:

| Model | Max | Price | A full run | Notes |
|---|---|---|---|---|
| **MiniMax H3 Max** *(default)* | 15s | $0.04/s | **$0.60** | cheapest by far, 768p, tuned for prompt adherence |
| Wan 3 Prime | 30s | $0.14/s | $2.80 at 20s | the only one that goes past 15s |
| Gemini Omni Flash 1.1 | 10s | $0.10/s | $1.00 | best measured quality per second, but very short |

Recommend MiniMax H3 Max unless they need more than 15 seconds. Ask how long their piece
is first — length is what actually forces the choice. Record it before `need`, so the
version printed is the chosen one:

    scripts/state.py model set <model-slug> <duration-seconds>

Then, for each template `need` printed, over MCP. This is **idempotent**: a workspace may
already have some of these; create nothing that exists.

1. `list_templates`. For a slug that already exists, do **not** create it again — list
   its versions and create only the named version if it is missing. Never delete or
   rename anything you did not create in this session.
2. `list_models` to resolve the version's `model_slug` → a real model id. **Resolve by
   slug; the `model_id_hint` may be stale.**
3. `create_template` only for a slug that does not exist, with the name, slug and
   output_type from its templates.json.
4. `create_version` for the named version, from its templates.json entry:
   - **Watching layer**: `system_instructions` is the full contents of
     `scripts/prompts/watching-layer.txt`; set temperature and max_tokens as specified.
   - **Generation versions**: pass `video_settings` exactly as written. Leave
     `system_instructions` unset and `variables` empty — messages-only, so the prompt is
     sent once and its quotes are not HTML-escaped (rule 4).
   - `duration` must be `null` with the integer inside `extensions` (rule 6). Copying the
     integer into `duration` is the commonest way to break this.
5. `activate_version` on that version. For `ugc-recreation` it is the model the user
   chose. For `ugc-character`, a template that already has an active version keeps it:
   that is the user's choice, and `need` prints it when the character state records it.
6. **Look again**: list the versions and confirm the named one is there and active.
   Then, and only then, record it:

       scripts/supagen.py record <slug> <version>

## 5. Record the model in BOTH places

**The REST invoke endpoint ignores `version_number` and always runs whatever version is
ACTIVE** — tested: a request for version 99, which does not exist, ran the active
version anyway. So Supagen decides *which model runs* and the state file decides *what
cost is quoted and what duration cap is enforced*. If they drift apart, the generate
scripts quote the wrong price for the wrong model.

- `ugc-recreation`: `scripts/state.py model set <model-slug> <duration-seconds>` (done
  in step 4).
- `ugc-character`: `scripts/character/state.py model set <model-slug> <duration-seconds>`;
  for `v1-5s-9x16`, `minimax-h3-max-reference-to-video` and 5.

Changing model later is always both:

    activate_version(...)                                  # over MCP
    scripts/state.py model set <slug> <seconds>            # locally

## 6. The check — nothing missing, nothing half set up

    scripts/supagen.py check <video>          # or: check --recreation [--watch] [--continuation]

It exits 1 and names each missing piece: the connection, the key, the workspace id, a
template not recorded, a template with no active version. Fix exactly what it names,
then run it again. **Run it again before the first generation of every video**
(`character-generate`, `generate`, `watch` do), because the storyboard (`character-shots`)
can name a motion-copy route the plan did not: creating its template is step 4 again,
free. The generate scripts also refuse a template that is not recorded.

## 7. Tell the user, then go on

In two lines: which templates were created or were already there, which model is active
and what a run costs. Then go on where the user was:

- after `video-lock`: production starts with `character-shots` (P1), as `video-lock` said;
- the quick test: the recreation path (AGENTS.md § Recreation), from a reference video
  (`ingest`) or from a prompt they describe (`script`), then `generate`.
