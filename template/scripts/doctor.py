#!/usr/bin/env python3
"""Preflight. Run this before anything else, and any time something behaves oddly.

Checks tools, python deps, .env shape and live API auth. Setup needs the tools, the
brain and Node (the Atlas opens during setup). The Monid key and the monid CLI are not
part of setup: they are asked for just in time, before the research first spends, and
are information lines until then. `--monid` is that moment's check: it makes both
required. Supagen is checked only once video intent is recorded (scripts/supagen.py,
the `supagen-setup` skill); before that it is one information line.
Never prints secret values --
only their length and prefix, so a mangled key is diagnosable without leaking it.

    scripts/doctor.py            # check everything
    scripts/doctor.py --quiet    # exit code only
    scripts/doctor.py --monid    # before the first spend: the Monid key and CLI are required
"""
import json, os, shutil, subprocess, sys, tempfile, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUIET = "--quiet" in sys.argv
# Before the research first spends (the `apps` skill, or any Monid script run first):
# the Monid key and CLI are required. Without the flag they are "comes later" lines.
MONID = "--monid" in sys.argv
FAIL, WARN = [], []
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import supagen                                   # the just-in-time Supagen record

# A user who asked only for a quick test of generating a video (the setup skill records
# it as the Supagen intent quick-test) needs neither Monid nor the Atlas's Node.
QUICK_TEST = (supagen.load_state().get("supagen") or {}).get("intent") == "quick-test"


def say(*a):
    if not QUIET:
        print(*a)


def ok(label, detail=""):
    say(f"  \033[32m✓\033[0m {label}" + (f"  {detail}" if detail else ""))


def bad(label, fix):
    FAIL.append((label, fix))
    say(f"  \033[31m✗\033[0m {label}")


def warn(label, fix):
    WARN.append((label, fix))
    say(f"  \033[33m!\033[0m {label}")


say("\ntools")
for tool, fix in [
    ("ffmpeg",  "brew install ffmpeg   (or: apt install ffmpeg)"),
    ("ffprobe", "ships with ffmpeg"),
    ("curl",    "preinstalled on macOS and most Linux"),
    ("python3", "https://www.python.org/downloads/"),
    ("monid",   "npm install -g @monid-ai/cli   (research stages R1-R4)"),
    ("node",    "https://nodejs.org  (the Atlas and the production scripts need it)"),
]:
    p = shutil.which(tool)
    if p:
        v = ""
        if tool == "node":
            # The Atlas runs its TypeScript readers straight through node (type stripping),
            # which needs 22.18 or newer; 18 ran the old Atlas but not this one.
            try:
                v = subprocess.run([p, "--version"], capture_output=True, text=True, timeout=10).stdout.strip()
                major, minor = (int(x) for x in v.lstrip("v").split(".")[:2])
                if (major, minor) < (22, 18):
                    (warn if QUICK_TEST else bad)(f"node {v} is too old for the Atlas",
                                                  "need Node 22.18+ -- https://nodejs.org (or: brew install node)")
                    continue
            except Exception:
                pass
        if tool == "ffmpeg":
            try:
                out = subprocess.run([p, "-version"], capture_output=True, text=True, timeout=10).stdout
                v = out.split("\n")[0].split(" version ")[-1].split()[0]
            except Exception:
                pass
        ok(tool, v)
    elif tool == "monid":
        # The research runs on it, but it comes with the Monid key, before the first spend.
        if MONID:
            bad(f"{tool} not found", fix)
        else:
            say(f"  - monid not installed yet (installed with the Monid key, before the research first spends: {fix.split('   ')[0]})")
    elif tool == "node":
        # The Atlas opens during setup, so setup needs Node; a quick test does not.
        (warn if QUICK_TEST else bad)(f"{tool} not found", fix)
    else:
        bad(f"{tool} not found", fix)

say("\nthe brain")
# Shipped read-only by install.sh; every phase from the niche read on reads it. A
# workspace without it was installed by an older kit: re-run install.sh.
BRAIN = os.path.join(ROOT, "brain")
for f in ["learnings-slideshows.md", "SLIDESHOW-ANATOMY.md", "ACCOUNT-ARCHITECTURE.md",
          "VIDEO-ANATOMY.md", "video-patterns.json", "learnings-video.md"]:
    path = os.path.join(BRAIN, f)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        ok(f"brain/{f}", f"{os.path.getsize(path) // 1024} KB")
    else:
        bad(f"brain/{f} missing", "re-run install.sh -- it ships the brain")

say("\npython environment")
VENV = os.path.join(ROOT, ".venv", "bin", "python3")
PY = VENV if os.path.exists(VENV) else sys.executable
if os.path.exists(VENV):
    ok(".venv", VENV)
else:
    bad(".venv missing", "python3 -m venv .venv && .venv/bin/pip install -r requirements.txt")


def has(mod):
    return subprocess.run([PY, "-c", f"import {mod}"], capture_output=True).returncode == 0


# The heavy packages (transcription, frame maths, compositing) are video only, in
# requirements-video.txt; the video section checks them once video intent exists.
VIDEO_MODS = [("numpy", "frame maths"), ("cv2", "green-screen compositing"),
              ("faster_whisper", "transcription")]
if all(has(m) for m, _ in VIDEO_MODS):
    ok("video packages", "numpy, cv2, faster_whisper")
else:
    say("  - video packages not installed (requirements-video.txt; installed just in time: the "
        "first niche video transcript, the first reference read, or supagen-setup)")

say("\ncredentials")
ENV = os.path.join(ROOT, ".env")
env = {}
if not os.path.exists(ENV):
    (bad if MONID else warn)(".env missing", "./ugckit key   -- it creates the file and asks you for the values")
else:
    raw = open(ENV).read()
    for i, line in enumerate(raw.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            bad(f".env line {i} has no '='", "each line must be KEY=value")
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
    # The classic failure: `echo VAR=x >> .env` with no trailing newline on the previous
    # line welds two variables together. Catch it by shape, never by printing the value.
    for k, v in env.items():
        if len(v) > 120 and "=" in v:
            bad(f"{k} looks like two variables welded together ({len(v)} chars)",
                "./ugckit key  -- it rewrites the lines cleanly")

    # The research runs on Monid, but the key is asked for just in time, before the first
    # spend (the setup skill, § The Monid key). Until then a missing key is information;
    # with --monid it fails.
    mk = env.get("MONID_API_KEY", "")
    if not mk and MONID:
        bad("MONID_API_KEY not set", "the research spends through it -- key at "
            "https://app.monid.ai/access/api-keys, then ./ugckit key")
    elif not mk:
        say("  - MONID_API_KEY not set (asked for before the research first spends, not now)")
    elif not mk.startswith("monid_"):
        warn(f"MONID_API_KEY does not start with 'monid_' ({len(mk)} chars)",
             "expected monid_<stage>_<secret> -- re-copy it")
    else:
        ok("MONID_API_KEY", f"{len(mk)} chars, starts {mk[:12]}…")
        # The CLI has its own store; a key only in .env runs nothing.
        if shutil.which("monid"):
            r = subprocess.run(["monid", "keys", "list"], capture_output=True, text=True,
                               env={**os.environ, "NO_COLOR": "1"})
            if r.returncode != 0 or "monid_" not in (r.stdout + r.stderr):
                warn("monid CLI has no stored key", "./ugckit key  -- re-enter the Monid key; "
                                                    "it registers it with the CLI as well")
            else:
                ok("monid CLI has a stored key")

    # The posting service and Codex are connected just in time, at the first send and the
    # first image run (the `posting-provider` and `images` skills). Neither is required
    # here; the state is printed as information so the user knows what is ahead.
    pk = env.get("POST_BRIDGE_API_KEY", "")
    if pk:
        ok("POST_BRIDGE_API_KEY", f"{len(pk)} chars, starts {pk[:8]}…")
    else:
        say("  - POST_BRIDGE_API_KEY not set (asked for at the first send, not now)")

say("\nlive auth")
mk = env.get("MONID_API_KEY", "")
if mk:
    # whoami is the cheapest authenticated call; balance is worth printing because
    # every research stage spends against it and an empty wallet fails as an HTML
    # error page that reads like something else entirely (AGENTS.md rule 13).
    def monid_get(path):
        req = urllib.request.Request(f"https://api.monid.ai/v1{path}",
                                     headers={"Authorization": f"Bearer {mk}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    try:
        who = monid_get("/auth/whoami")
        ws, user = who.get("workspace") or {}, who.get("user") or {}
        ok("Monid API key accepted",
           ws.get("name") or ws.get("slug") or user.get("email") or user.get("userId") or "")
        try:
            b = (monid_get("/wallet/balance") or {}).get("balance") or {}
            val = b.get("value")
            if val is not None:
                (ok if val > 0.10 else warn)(
                    f"Monid balance ${val:.2f} {b.get('currency','')}".rstrip(),
                    "top up at https://api.monid.ai/wallet")
        except Exception:
            pass                              # balance is a nicety, not a gate
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            bad(f"Monid rejected the API key ({e.code})",
                "check .env for a mangled key -- see the welded-variable check above")
        else:
            bad(f"Monid returned HTTP {e.code}", e.read()[:200].decode(errors="replace"))
    except Exception as e:
        warn(f"could not reach Monid ({e})", "check your network, then re-run")

say("\ncodex (slideshow pictures; checked again at the first image run)")
cx = shutil.which("codex")
if cx:
    try:
        r = subprocess.run([cx, "login", "status"], capture_output=True, text=True, timeout=20)
        line = (r.stdout + r.stderr).strip().splitlines()
        say(f"  - codex found; login: {line[-1] if line else 'unknown'}")
    except Exception as e:
        say(f"  - codex found; login status not read ({e})")
else:
    say("  - codex not found (npm install -g @openai/codex -- needed only for the pictures, at the first image run)")
link = os.path.join(ROOT, ".agents", "skills")
if os.path.islink(link) and os.path.isdir(os.path.join(ROOT, ".claude", "skills")):
    say("  - .agents/skills -> .claude/skills: Codex sees the same skills")
else:
    say("  - .agents/skills link missing: Codex will not list the skills (re-run install.sh, or: mkdir -p .agents && ln -s ../.claude/skills .agents/skills)")

say("\nvideo generation (Supagen; set up just in time by the supagen-setup skill)")
# Setup never asks for Supagen. These checks run only once video intent is recorded: a
# locked video plan, the user's quick generation test, or a workspace set up before
# Supagen left setup (setup done and a SUPAGEN_API_KEY: supagen.py reads it as done).
SG = supagen.record(supagen.load_state(), env)
if SG.get("status") == "none":
    say("  - Supagen not set up (needed only to generate video; brought in after a video plan is locked)")
else:
    say(f"  - Supagen {SG.get('status')}, intent {SG.get('intent', '?')}")
    for mod, why in VIDEO_MODS:
        if not has(mod):
            bad(f"{mod} missing ({why})", ".venv/bin/pip install -r requirements-video.txt")
    for k, minlen in [("SUPAGEN_API_KEY", 20), ("SUPAGEN_WORKSPACE_ID", 20)]:
        v = env.get(k, "")
        if not v:
            bad(f"{k} not set", "./ugckit key supagen" if k == "SUPAGEN_API_KEY" else
                "agent: list_workspaces over MCP, then  ./ugckit workspace <id>")
        elif len(v) < minlen:
            bad(f"{k} is only {len(v)} chars, expected >= {minlen}",
                "re-copy the whole value from Supagen, then ./ugckit key supagen")
        else:
            ok(k, f"{len(v)} chars, starts {v[:6]}…")

    key, ws = env.get("SUPAGEN_API_KEY"), env.get("SUPAGEN_WORKSPACE_ID")
    if key and ws:
        # POST /api/v1/files is the cheapest authenticated call that actually works.
        # (GET /api/v1/files returns 401 even with a valid key -- do not use it as a probe.)
        boundary = "----ugckitprobe"
        body = b""
        for name, val in [("workspace_id", ws), ("purpose", "invocation_input")]:
            body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{val}\r\n".encode()
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
                 f"filename=\"probe.txt\"\r\nContent-Type: text/plain\r\n\r\nok\r\n").encode()
        body += f"--{boundary}--\r\n".encode()
        req = urllib.request.Request("https://supagen.dev/api/v1/files", data=body, method="POST",
                                     headers={"Authorization": f"Bearer {key}",
                                              "Content-Type": f"multipart/form-data; boundary={boundary}"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                json.loads(r.read())
                ok("Supagen API key accepted")
        except urllib.error.HTTPError as e:
            if e.code == 401:
                bad("Supagen rejected the API key (401)",
                    "check .env for a mangled key -- see the welded-variable check above")
            else:
                bad(f"Supagen returned HTTP {e.code}", e.read()[:200].decode(errors="replace"))
        except Exception as e:
            warn(f"could not reach Supagen ({e})", "check your network, then re-run")

    # We can see whether the server is configured. We cannot see whether the user has
    # approved the OAuth connection in their browser -- only calling a tool proves that.
    found = []
    for rel, agent in supagen.MCP_FILES:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        try:
            cfg = json.load(open(path)).get("mcpServers", {}).get("supagen", {})
        except Exception:
            warn(f"{rel} is not valid JSON", "fix or remove it, then: scripts/supagen.py mcp")
            continue
        if cfg.get("url") == supagen.SERVER:
            found.append(agent)
        elif cfg:
            warn(f"{rel} points somewhere unexpected",
                 f"the server is {supagen.SERVER} over Streamable HTTP -- scripts/supagen.py mcp")
    if found:
        ok("supagen server configured", " and ".join(found))
        warn("cannot verify OAuth approval from here",
             "in the agent: Claude Code /mcp, Cursor reload -- then call ping")
    else:
        warn("no Supagen MCP config", "scripts/supagen.py mcp writes it; then restart the agent once")

    # The templates: created just in time, only those a locked plan needs. What exists is
    # recorded by `supagen.py record`; `supagen.py check <video>` says what a video still needs.
    tpl = SG.get("templates") or {}
    if tpl:
        ok("Supagen templates recorded", ", ".join(f"{k} {v.get('version')}" for k, v in sorted(tpl.items())))
    else:
        say("  - no Supagen templates recorded yet (supagen-setup creates the ones a locked plan needs)")

    # The character model (scripts/character/models.json), when ugc-character is recorded.
    if "ugc-character" in tpl:
        CHR_STATE = os.path.join(ROOT, "pipeline", "character", "state.json")
        CHR_MODELS = os.path.join(ROOT, "scripts", "character", "models.json")
        chr_model = None
        if os.path.exists(CHR_STATE):
            try:
                chr_model = (json.load(open(CHR_STATE)).get("model") or {}).get("slug")
            except Exception:
                pass
        try:
            known = json.load(open(CHR_MODELS))["known_model_limits"]
        except Exception:
            known = {}
        if not chr_model:
            warn("character model not recorded",
                 "scripts/character/state.py model set <slug> <seconds> (the supagen-setup skill)")
        elif chr_model not in known:
            warn(f"character model {chr_model} is not in scripts/character/models.json",
                 "run: scripts/character/state.py model set <slug> <seconds> with a known slug")
        else:
            ok("character model recorded", chr_model)

    # The OCR test of a character video's app screen (the hero element must read).
    if shutil.which("tesseract"):
        ok("OCR for character videos", "tesseract")
    elif shutil.which("swift") and sys.platform == "darwin":
        ok("OCR for character videos", "macOS Vision, through swift")
    else:
        warn("no OCR engine for character videos with app insertion",
             "brew install tesseract  (macOS)  |  sudo apt install tesseract-ocr  (Debian/Ubuntu)")

    lib = os.path.expanduser(env.get("LIBRARY_DIR", ""))
    if not lib:
        say("  - LIBRARY_DIR not set (only the `video-plan` skill reads it)")
    elif not os.path.exists(os.path.join(lib, "library", "hooks.jsonl")):
        warn(f"LIBRARY_DIR has no library/hooks.jsonl ({lib})", "check the path")
    else:
        n = sum(1 for _ in open(os.path.join(lib, "library", "hooks.jsonl")))
        ok("LIBRARY_DIR", f"{n} hooks")

say("")
if FAIL:
    say(f"\033[31m{len(FAIL)} blocking problem(s):\033[0m")
    for label, fix in FAIL:
        say(f"  {label}\n      → {fix}")
if WARN:
    say(f"\033[33m{len(WARN)} warning(s):\033[0m")
    for label, fix in WARN:
        say(f"  {label}\n      → {fix}")
if not FAIL and not WARN:
    say("\033[32meverything checks out.\033[0m")
say("")
sys.exit(1 if FAIL else 0)
