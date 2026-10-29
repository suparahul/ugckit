#!/usr/bin/env python3
"""Supagen, just in time. Setup never asks for it: the research path does not use it.

Supagen is needed only to generate video. The `supagen-setup` skill brings it in after a
video plan is locked (video-lock), or when the user asks only for a quick generation test.
This file is the record of that work, in pipeline/state/pipeline.json under "supagen":

    {"status": "none|pending|done", "intent": "plan:<video>|quick-test|existing", "ts": ...,
     "templates": {"<slug>": {"version": "<name>", "active": true, "ts": ..., "source": ...}}}

    supagen.py status                      the record, and what is still missing
    supagen.py intent <plan:<video>|quick-test>   video intent appeared: status pending
    supagen.py done                        connection and key checked: status done
    supagen.py mcp                         write the Supagen server into .mcp.json and .cursor/mcp.json
    supagen.py need <video> | --recreation [--watch] [--continuation]
                                           the templates and versions that video needs, as json
    supagen.py record <slug> <version>     the agent saw it over MCP: it exists and is active
    supagen.py check <video> | --recreation [--watch] [--continuation] | --template <slug>
                                           exit 1, with what is missing, unless all is in place

Which templates a character video needs: the storyboard's shots once they exist
(pipeline/character/<video>/shots/*.json), else the locked plan.json. A segment of type
C, M, R or P is never generated. An X shot runs its motion-copy route's template
(scripts/character/models.json motion_copy); every other generated segment runs
ugc-character. The storyboard can change a route, so `check` runs again before the first
generation, and creating what it names is free.

An existing workspace (setup done and a SUPAGEN_API_KEY in .env, from before Supagen left
setup) is read as done, with the templates the old setup created.
"""
import glob, json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "pipeline", "state", "pipeline.json")
CHAR_STATE = os.path.join(ROOT, "pipeline", "character", "state.json")
ENV = os.path.join(ROOT, ".env")
SERVER = "https://mcp.supagen.dev/mcp"
MCP_FILES = [(".mcp.json", "Claude Code"), (os.path.join(".cursor", "mcp.json"), "Cursor")]
NOT_GENERATED = ("C", "M", "R", "P")


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def load_json(p, default=None):
    try:
        with open(p) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def env():
    out = {}
    if os.path.exists(ENV):
        for line in open(ENV).read().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def load_state():
    return load_json(STATE) or {"version": 1, "projects": {}, "setup": {"status": "pending"}, "model": {}}


def save_state(d):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, indent=2)
    os.replace(tmp, STATE)


def specs():
    """{slug: template} from both desired-state files."""
    out = {}
    for rel in ("scripts/templates.json", "scripts/character/templates.json"):
        for t in (load_json(os.path.join(ROOT, rel)) or {}).get("templates", []):
            out[t["slug"]] = t
    return out


def record(d=None, e=None):
    """The supagen record, with an existing workspace read as done (not written)."""
    d = d if d is not None else load_state()
    s = d.get("supagen")
    if s:
        return s
    e = e if e is not None else env()
    if (d.get("setup") or {}).get("status") == "done" and e.get("SUPAGEN_API_KEY"):
        # The old setup created these three, every time; the model in state is the active one.
        tpl = {}
        for slug, model in (("video-watching-layer", None),
                            ("ugc-recreation", (d.get("model") or {}).get("slug")),
                            ("ugc-character", ((load_json(CHAR_STATE) or {}).get("model") or {}).get("slug"))):
            if slug == "ugc-character" and not model:
                continue
            v = version_for(specs().get(slug) or {}, model)
            if v:
                tpl[slug] = {"version": v, "active": True, "ts": now(), "source": "existing setup"}
        return {"status": "done", "intent": "existing", "ts": now(), "templates": tpl}
    return {"status": "none"}


def migrate():
    """Write the derived record once, so the existing workspace is recorded as done."""
    d = load_state()
    if "supagen" not in d:
        s = record(d)
        if s.get("status") != "none":
            d["supagen"] = s
            save_state(d)
    return d


def version_for(t, model=None):
    """The version name that should be active: the one for the recorded model, else the
    one marked activate."""
    vs = t.get("versions") or []
    if model:
        for v in vs:
            if v.get("model_slug") == model:
                return v.get("name")
    for v in vs:
        if v.get("activate"):
            return v.get("name")
    return vs[0].get("name") if vs else None


def motion_routes():
    spec = load_json(os.path.join(ROOT, "scripts", "character", "models.json")) or {}
    mc = spec.get("motion_copy") or spec.get("face_replace") or {}
    return mc.get("default_route"), mc.get("routes") or {}


def need_video(video):
    """[(slug, why)] for one character video."""
    vd = os.path.join(ROOT, "pipeline", "character", video)
    if not os.path.isdir(vd):
        sys.exit(f"no pipeline/character/{video} -- lock the plan first (video-lock)")
    default, routes = motion_routes()
    out = {}

    def route_tpl(route, why):
        rt = routes.get(route) or {}
        if not rt:
            sys.exit(f"{why}: motion-copy route {route!r} is not in models.json motion_copy.routes "
                     "-- choose another in character-shots")
        if rt.get("provider") == "fal":
            return                                  # fal.ai, not Supagen
        if rt.get("template"):
            out.setdefault(rt["template"], f"{why} (motion copy, route {route})")

    shots = sorted(glob.glob(os.path.join(vd, "shots", "*.json")))
    if shots:
        for p in shots:
            seg = os.path.basename(p)[:-5]
            kind = seg.split("-")[-1].upper()
            if kind in NOT_GENERATED:
                continue
            if kind == "X":
                s = load_json(p) or {}
                fx = s.get("motion_copy") or s.get("face_replace") or {}
                route_tpl(fx.get("route") or default, f"shot {seg}")
            else:
                out.setdefault("ugc-character", f"shot {seg}")
        return out, "the storyboard"
    plan = load_json(os.path.join(vd, "plan.json"))
    if not plan:
        sys.exit(f"no plan.json in pipeline/character/{video} -- lock the plan first (video-lock)")
    out["ugc-character"] = "the character's segments"
    try:
        sys.path.insert(0, os.path.join(ROOT, "scripts", "character"))
        import bridge
        for b in plan.get("beats") or []:
            if bridge.motion_copy_ref(plan, b):
                route_tpl(default, f"beat {b.get('id')}")
    except Exception as ex:                         # the plan still needs ugc-character
        print(f"note: motion-copy beats not read ({ex}); the storyboard check catches them",
              file=sys.stderr)
    return out, "the locked plan"


def need_recreation(watch, continuation):
    out = {"ugc-recreation": "stage 6, generate"}
    if watch:
        out["video-watching-layer"] = "stage 2, watch (a reference video)"
    if continuation:
        out["ugc-continuation"] = "a piece longer than the model's cap"
    return out, "the recreation path"


def with_versions(need):
    """[{slug, version, why}] with the version each should have active."""
    d = load_state()
    sp = specs()
    rows = []
    for slug, why in need.items():
        model = None
        if slug == "ugc-recreation":
            model = (d.get("model") or {}).get("slug")
        elif slug == "ugc-character":
            model = ((load_json(CHAR_STATE) or {}).get("model") or {}).get("slug")
        t = sp.get(slug)
        if not t:
            sys.exit(f"{slug} is not in scripts/templates.json or scripts/character/templates.json")
        rows.append({"slug": slug, "version": version_for(t, model), "why": why,
                     "file": "scripts/character/templates.json" if slug.startswith("ugc-character")
                     else "scripts/templates.json"})
    return rows


def parse_need(args):
    if not args:
        sys.exit("usage: supagen.py need|check <video> | --recreation [--watch] [--continuation]")
    if args[0] == "--recreation":
        return need_recreation("--watch" in args, "--continuation" in args)
    return need_video(args[0])


def missing(rows, s, e):
    """What is not in place, one line each."""
    out = []
    if s.get("status") != "done":
        out.append("Supagen is not connected (run the supagen-setup skill)")
    for k in ("SUPAGEN_API_KEY", "SUPAGEN_WORKSPACE_ID"):
        if not e.get(k):
            out.append(f"{k} not set in .env (the supagen-setup skill)")
    have = s.get("templates") or {}
    for r in rows:
        h = have.get(r["slug"])
        if not h:
            out.append(f"template {r['slug']} not recorded: create it with version {r['version']} "
                       f"({r['why']}), activate it, then: scripts/supagen.py record {r['slug']} {r['version']}")
        elif not h.get("active"):
            out.append(f"template {r['slug']} has no active version recorded")
    return out


def write_mcp():
    wrote = []
    for rel, agent in MCP_FILES:
        p = os.path.join(ROOT, rel)
        cfg = load_json(p, None) if os.path.exists(p) else {}
        if cfg is None:
            sys.exit(f"{rel} is not valid JSON -- fix or remove it, then run this again")
        servers = cfg.setdefault("mcpServers", {})
        if (servers.get("supagen") or {}).get("url") == SERVER:
            print(f"  {rel}: supagen already there ({agent})")
            continue
        servers["supagen"] = {"type": "http", "url": SERVER}
        os.makedirs(os.path.dirname(p) or ROOT, exist_ok=True)
        with open(p, "w") as f:
            json.dump(cfg, f, indent=2)
            f.write("\n")
        wrote.append(f"{rel} ({agent})")
    if wrote:
        print("wrote " + ", ".join(wrote))
        print("Restart the agent once so it reads the new server, then approve Supagen in the "
              "browser (Claude Code: /mcp, select supagen, Authenticate).")


def main():
    a = sys.argv[1:]
    cmd = a[0] if a else "status"
    a = a[1:]
    if cmd in ("-h", "--help", "help"):
        print(__doc__)
        return
    d = migrate()
    s = record(d)
    if cmd == "status":
        print(json.dumps(s, indent=2))
        return
    if cmd == "intent":
        if not a or not (a[0] == "quick-test" or a[0].startswith("plan:")):
            sys.exit("usage: supagen.py intent <plan:<video>|quick-test>")
        s = d.get("supagen") or {"status": "none"}
        if s.get("status") != "done":
            s["status"] = "pending"
        s["intent"], s["ts"] = a[0], now()
        d["supagen"] = s
        save_state(d)
        print(f"supagen {s['status']}  intent {a[0]}")
        return
    if cmd == "done":
        e = env()
        miss = [k for k in ("SUPAGEN_API_KEY", "SUPAGEN_WORKSPACE_ID") if not e.get(k)]
        if miss:
            sys.exit(f"not done: {', '.join(miss)} not set -- the supagen-setup skill, steps 2 and 3")
        s = d.get("supagen") or {}
        s.update({"status": "done", "ts": now()})
        s.setdefault("intent", "quick-test")
        d["supagen"] = s
        save_state(d)
        print("supagen done")
        return
    if cmd == "mcp":
        write_mcp()
        return
    if cmd == "record":
        if len(a) < 2:
            sys.exit("usage: supagen.py record <slug> <version>")
        slug, version = a[0], a[1]
        t = specs().get(slug)
        if not t:
            sys.exit(f"{slug} is not in the desired state (scripts/templates.json, scripts/character/templates.json)")
        if version not in [v.get("name") for v in t.get("versions") or []]:
            sys.exit(f"{version} is not a version of {slug} in its templates.json")
        s = d.get("supagen") or {"status": "pending"}
        s.setdefault("templates", {})[slug] = {"version": version, "active": True, "ts": now(),
                                               "source": "seen over MCP"}
        d["supagen"] = s
        save_state(d)
        print(f"recorded {slug} {version} (active)")
        return
    if cmd == "need":
        need, src = parse_need(a)
        print(json.dumps({"from": src, "templates": with_versions(need)}, indent=2))
        return
    if cmd == "check":
        e = env()
        if a[:1] == ["--template"]:
            if len(a) < 2:
                sys.exit("usage: supagen.py check --template <slug>")
            rows = [{"slug": a[1], "version": "(see templates.json)", "why": "this run"}]
            src = "this run"
        else:
            need, src = parse_need(a)
            rows = with_versions(need)
        miss = missing(rows, s, e)
        if miss:
            print(f"Supagen is not ready for {src}:", file=sys.stderr)
            for m in miss:
                print(f"  - {m}", file=sys.stderr)
            print("Run the supagen-setup skill: it connects Supagen and creates only what is missing.",
                  file=sys.stderr)
            sys.exit(1)
        print(f"Supagen ready for {src}: " + ", ".join(r["slug"] for r in rows))
        return
    sys.exit(f"unknown command {cmd!r} -- see: supagen.py --help")


if __name__ == "__main__":
    main()
