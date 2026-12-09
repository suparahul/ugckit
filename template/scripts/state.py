#!/usr/bin/env python3
"""Pipeline state. The orchestrator's single source of truth for what is done.

A file existing on disk is not proof a stage completed -- it may be from an abandoned
attempt. Only this file counts.

    state.py show <project>
    state.py init <project>
    state.py set <project> <stage> <pending|running|done|failed> [note]
                                                    # stages: setup, product..teardown (R0-R5),
                                                    # apps-learnings, niche, accounts, handles,
                                                    # strategy, production (S1-S6)
    state.py note <project> <text>
    state.py cost <project> <usd> <what>
    state.py cap <project> r1 [usd]                 # the R1 cost cap the user approved once,
                                                    # for all rounds; no usd: prints "cap<TAB>spent"
                                                    # (cap "none" when there is none)
    state.py projects

A video's state is not here: a recreation is a planned video (the reference-read skill,
then video planning), and production keeps pipeline/character/state.json. The stages 1-9
of the recreation path from before, a project's flow and entry, the model record and the
feedback notes of a state file written before are shown read-only by `show`.
    state.py niche <project> <text>                 # the niche: a short phrase
    state.py app <project> <app> [note]             # an app in the niche (the unit of research)
    state.py app-set <project> <app> <key> <value>  # round, posts, views, evidence, note
    state.py apps <project>                         # the app ledger, as tsv
    state.py apps-confirmed <project> [app ...]     # the user confirmed the app list in chat (all the
                                                    # ledger's apps when none is named); R2 starts
                                                    # only on a confirmed app
    state.py confirmed-apps <project>               # the confirmed apps, one a line
    state.py handle <project> <app> <handle> [evidence]   # a handle that promotes that app
    state.py handle-set <project> <app> <handle> <key> <value>
    state.py handles <project> [app]                # the handle ledger, as tsv
    state.py reject <project> <handle> <reason>     # a false positive, so it is never re-examined
    state.py rejected <project>
    state.py to-check <project> [app]               # the kept handles the user has not checked yet,
                                                    # as profile links: the list sent in chat
    state.py checked <project> <handle> [...]       # the user opened the profile and confirmed a
                                                    # dedicated promoter; only these are harvested
"""
import fcntl, json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "pipeline", "state", "pipeline.json")

RESEARCH = ["product", "apps", "network", "harvest", "deepen", "teardown"]
# The slideshow path (AGENTS.md § The slideshow path): after the teardowns, the cross-app
# read, the niche, the account set, the handles, the strategy, then production. The
# canvas in the Atlas derives "filled" from files; these flags are the orchestrator's own
# "what is done" record, set by the skill that finishes each phase.
SLIDESHOW = ["apps-learnings", "niche", "accounts", "handles", "strategy", "production"]
STAGES = ["setup"] + RESEARCH + SLIDESHOW
# The stages of the recreation path before it became a planned video. A state file written
# before keeps them; `show` prints them read-only and `set` refuses them.
LEGACY = ["ingest", "watch", "transcribe", "breakdown", "script", "generate", "review",
          "composite", "deliver"]
LEGACY_MSG = ("a recreation is a planned video now: read the reference (the reference-read skill), plan it "
              "(video-plan), and make it in the character pipeline")

# Display numbers. The research half is R0-R5, the slideshow path S1-S6.
NUM = {s: f"R{i}" for i, s in enumerate(RESEARCH, 0)}
NUM.update({s: f"S{i}" for i, s in enumerate(SLIDESHOW, 1)})
NUM["setup"] = "0"

HANDLE_KEYS = ("harvested", "deep", "views", "posts", "winner", "evidence", "note", "own", "checked",
               "bar", "promo")
APP_KEYS = ("round", "posts", "views", "evidence", "note", "sound")

EMPTY_RESEARCH = {"niche": "", "product": "", "apps": {}, "rejected": {}}


def load():
    if not os.path.exists(STATE):
        return {"version": 1, "projects": {}, "setup": {"status": "pending"}}
    with open(STATE) as f:
        return json.load(f)


def save(d):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, indent=2)
    os.replace(tmp, STATE)          # atomic: a killed run never leaves half a state file


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def usd(v):
    # A research call costs fractions of a cent. Rounding those to "$0.00" reads as
    # free, which is the wrong thing to tell someone about money they are spending.
    return f"${v:.2f}" if v >= 0.01 else f"${v:.4f}"


def project(d, name, create=False):
    if name not in d["projects"]:
        if not create:
            sys.exit(f"unknown project '{name}' -- run: state.py init {name}")
        d["projects"][name] = {
            "created": now(),
            "stages": {s: {"status": "pending"} for s in STAGES},
            "research": dict(EMPTY_RESEARCH, apps={}, rejected={}),
            "notes": [], "costs": [],
        }
    p = d["projects"][name]
    # A project written before the research stages existed is missing their keys. Fill
    # them in on read so an old state file resumes instead of crashing.
    p.setdefault("research", {})
    for k, v in EMPTY_RESEARCH.items():
        p["research"].setdefault(k, dict(v) if isinstance(v, dict) else v)
    for s in STAGES:
        p["stages"].setdefault(s, {"status": "pending"})
    return p


def app_row(p, app, create=False):
    apps = p["research"]["apps"]
    if app not in apps:
        if not create:
            sys.exit(f"'{app}' is not in the app ledger -- run: state.py app <project> {app}")
        apps[app] = {"added": now(), "handles": {}}
    apps[app].setdefault("handles", {})
    return apps[app]


def handle_row(p, app, handle, create=False):
    h = app_row(p, app, create=create)["handles"]
    if handle not in h:
        if not create:
            sys.exit(f"'{handle}' is not in the ledger for {app} -- run: "
                     f"state.py handle <project> {app} {handle} \"<evidence>\"")
        h[handle] = {"added": now()}
    return h[handle]


def all_handles(p, app=None):
    for a, row in p["research"]["apps"].items():
        if app is None or a == app:
            for h, r in row.get("handles", {}).items():
                yield a, h, r


def cmd_show(name):
    d = load()
    p = project(d, name)
    print(f"project  {name}   created {p['created']}")
    print(f"setup    {d['setup']['status']}")
    r = p["research"]
    if r.get("niche"):
        apps = r["apps"]
        nh = sum(1 for _ in all_handles(p))
        print(f"niche    {r['niche']}   ({len(apps)} apps, {nh} handles, "
              f"{len(r['rejected'])} rejected)")
        for a, row in apps.items():
            hs = row.get("handles", {})
            done = sum(1 for h in hs.values() if h.get("harvested") == "yes")
            print(f"  app    {a:<20} {len(hs)} handles, {done} harvested"
                  + (f"   {row['note']}" if row.get("note") else ""))
    print()
    for s in STAGES:
        if s == "setup":
            continue
        st = p["stages"][s]
        mark = {"done": "[x]", "running": "[~]", "failed": "[!]"}.get(st["status"], "[ ]")
        extra = f"   {st.get('note','')}" if st.get("note") else ""
        print(f"  {mark} {NUM[s]:<3} {s:<14} {st['status']:<9}{extra}")
        if s in ("teardown", "production"):
            print()
    old = {s: p["stages"][s] for s in LEGACY if p["stages"].get(s, {}).get("status", "pending") != "pending"}
    m = d.get("model") or {}
    if old or m or p.get("flow") or p.get("entry"):
        print("legacy recreation (read only; a recreation is now a planned video):")
        if p.get("flow") or p.get("entry"):
            print(f"   flow={p.get('flow')}   entry={p.get('entry')}")
        if m:
            print(f"   model {m.get('slug')}  {m.get('duration_s')}s (ugc-recreation, before the routes)")
        for s, st in old.items():
            print(f"   {s:<14} {st['status']}" + (f"   {st['note']}" if st.get("note") else ""))
        print()
    total = sum(c["usd"] for c in p["costs"])
    if p["costs"]:
        print(f"\nspend (computed): {usd(total)}")
        for c in p["costs"]:
            print(f"   {usd(c['usd']):>9}  {c['what']}")
    if p["notes"]:
        print("\nnotes:")
        for n in p["notes"][-10:]:
            print(f"   {n['ts']}  {n['text']}")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    a = sys.argv[2:]

    if cmd in ("model", "entry", "feedback", "feedback-done"):
        sys.exit(f"state.py {cmd}: {LEGACY_MSG}. A model is chosen per route: "
                 "scripts/character/state.py model set <slug> <seconds>")

    if cmd == "projects":
        d = load()
        for n in list(d["projects"]):
            p = project(d, n)
            done = sum(1 for s in STAGES[1:] if p["stages"][s]["status"] == "done")
            print(f"{n:<24} {done}/{len(STAGES) - 1} stages")
        return

    if cmd == "show":
        if not a:
            sys.exit("usage: state.py show <project>")
        cmd_show(a[0]); return

    if cmd == "init":
        if not a or len(a) > 1:
            sys.exit("usage: state.py init <project>" + (
                f"  ({' '.join(a[1:])}: {LEGACY_MSG})" if len(a) > 1 else ""))
        d = load()
        project(d, a[0], create=True)
        save(d)
        print(f"initialised {a[0]}")
        return

    if cmd == "niche":
        if len(a) < 2:
            sys.exit("usage: state.py niche <project> <text>")
        d = load()
        project(d, a[0], create=True)["research"]["niche"] = " ".join(a[1:])
        save(d)
        print(f"{a[0]}.niche = {' '.join(a[1:])}")
        return

    if cmd == "app":
        if len(a) < 2:
            sys.exit("usage: state.py app <project> <app> [note]")
        d = load()
        row = app_row(project(d, a[0], create=True), a[1], create=True)
        if len(a) > 2:
            row["note"] = " ".join(a[2:])
        save(d)
        print(f"app {a[1]}  ({len(row['handles'])} handles)")
        return

    if cmd == "app-set":
        if len(a) < 4:
            sys.exit("usage: state.py app-set <project> <app> <key> <value>\n"
                     f"  keys: {', '.join(APP_KEYS)}")
        d = load()
        row = app_row(project(d, a[0], create=True), a[1])
        val = " ".join(a[3:])
        row[a[2]] = int(val) if val.isdigit() else val
        save(d)
        print(f"{a[1]}.{a[2]} = {row[a[2]]}")
        return

    if cmd == "apps":
        if not a:
            sys.exit("usage: state.py apps <project>")
        d = load()
        p = project(d, a[0])
        for name, row in p["research"]["apps"].items():
            hs = row.get("handles", {})
            views = sum(int(h.get("views") or 0) for h in hs.values()) or row.get("views", "")
            print("\t".join(str(x) for x in [
                name, len(hs), sum(1 for h in hs.values() if h.get("harvested") == "yes"),
                views, row.get("round", ""), row.get("note", "")]))
        return

    if cmd == "apps-confirmed":
        if not a:
            sys.exit("usage: state.py apps-confirmed <project> [app ...]")
        d = load()
        p = project(d, a[0])
        apps = p["research"]["apps"]
        names = a[1:] or list(apps)
        if not names:
            sys.exit("no apps in the ledger yet -- the competitor search adds them: state.py app <project> <app>")
        for name in names:
            app_row(p, name)["confirmed"] = "yes"
            print(f"app {name}  confirmed by the user")
        save(d)
        return

    if cmd == "confirmed-apps":
        if not a:
            sys.exit("usage: state.py confirmed-apps <project>")
        for name, row in project(load(), a[0])["research"]["apps"].items():
            if row.get("confirmed") == "yes":
                print(name)
        return

    if cmd == "handle":
        if len(a) < 3:
            sys.exit("usage: state.py handle <project> <app> <handle> [evidence]")
        name, app, handle = a[0], a[1], a[2].lstrip("@")
        d = load()
        p = project(d, name, create=True)
        if handle in p["research"]["rejected"]:
            del p["research"]["rejected"][handle]       # a reversed decision, on purpose
        row = handle_row(p, app, handle, create=True)
        if len(a) > 3:
            row["evidence"] = " ".join(a[3:])
        save(d)
        print(f"{handle}  -> {app}")
        return

    if cmd == "handle-set":
        if len(a) < 5:
            sys.exit("usage: state.py handle-set <project> <app> <handle> <key> <value>\n"
                     f"  keys: {', '.join(HANDLE_KEYS)}")
        name, app, handle, key = a[0], a[1], a[2].lstrip("@"), a[3]
        val = " ".join(a[4:])
        d = load()
        row = handle_row(project(d, name, create=True), app, handle)
        row[key] = int(val) if val.isdigit() else val
        save(d)
        print(f"{handle}.{key} = {row[key]}")
        return

    if cmd == "handles":
        if not a:
            sys.exit("usage: state.py handles <project> [app]")
        d = load()
        p = project(d, a[0])
        want = a[1] if len(a) > 1 else None
        if want is not None and want not in p["research"]["apps"]:
            sys.exit(f"'{want}' is not in the app ledger -- run: state.py apps {a[0]}")
        rows = list(all_handles(p, want))
        # Sorted by views so the ranking that decides the deep dive is visible here too.
        for app, h, r in sorted(rows, key=lambda t: -int(t[2].get("views") or 0)):
            print("\t".join([h, app, str(r.get("views", "")),
                             str(r.get("harvested", "")), str(r.get("deep", "")),
                             str(r.get("evidence", "") or r.get("note", ""))]))
        return

    if cmd == "reject":
        if len(a) < 3:
            sys.exit("usage: state.py reject <project> <handle> <reason>")
        d = load()
        p = project(d, a[0], create=True)
        handle = a[1].lstrip("@")
        for app in p["research"]["apps"].values():
            app.get("handles", {}).pop(handle, None)
        p["research"]["rejected"][handle] = {"reason": " ".join(a[2:]), "ts": now()}
        save(d)
        print(f"{handle}  rejected: {' '.join(a[2:])}")
        return

    if cmd == "to-check":
        if not a:
            sys.exit("usage: state.py to-check <project> [app]")
        p = project(load(), a[0])
        want = a[1] if len(a) > 1 else None
        rows = [(app, h, r) for app, h, r in all_handles(p, want)
                if r.get("checked") != "yes" and r.get("harvested") != "yes"]
        if not rows:
            print("nothing to check: every kept handle is checked")
            return
        for app, h, r in rows:
            print(f"https://www.tiktok.com/@{h}  ({app})")
        return

    if cmd == "checked":
        if len(a) < 2:
            sys.exit("usage: state.py checked <project> <handle> [handle ...]")
        d = load()
        p = project(d, a[0])
        for handle in (x.lstrip("@") for x in a[1:]):
            hit = [row for _, h, row in all_handles(p) if h == handle]
            if not hit:
                print(f"{handle}  is not in the handle ledger -- add it first: state.py handle {a[0]} <app> {handle}")
                continue
            for row in hit:
                row["checked"] = "yes"
            print(f"{handle}  checked by the user")
        save(d)
        return

    if cmd == "rejected":
        if not a:
            sys.exit("usage: state.py rejected <project>")
        d = load()
        for h, r in project(d, a[0])["research"]["rejected"].items():
            print(f"{h}\t{r['reason']}")
        return

    if cmd == "set":
        if len(a) < 3:
            sys.exit("usage: state.py set <project> <stage> <pending|running|done|failed>")
        name, stage, status = a[0], a[1], a[2]
        if stage in LEGACY:
            sys.exit(f"{stage}: {LEGACY_MSG}")
        if stage not in STAGES:
            sys.exit(f"unknown stage '{stage}' -- one of {', '.join(STAGES)}")
        if status not in ("pending", "running", "done", "failed"):
            sys.exit("status must be pending|running|done|failed")
        d = load()
        if stage == "setup":
            d["setup"] = {"status": status, "ts": now()}
        else:
            p = project(d, name, create=True)
            p["stages"][stage] = {"status": status, "ts": now()}
            if len(a) > 3:
                p["stages"][stage]["note"] = " ".join(a[3:])
        save(d)
        print(f"{name}.{stage} = {status}")
        return

    if cmd == "note":
        d = load()
        project(d, a[0], create=True)["notes"].append({"ts": now(), "text": " ".join(a[1:])})
        save(d); print("noted"); return

    if cmd == "cost":
        if len(a) < 3:
            sys.exit("usage: state.py cost <project> <usd> <what>")
        try:
            float(a[1])
        except ValueError:
            sys.exit(f"cost must be a number, got '{a[1]}'")
        d = load()
        p = project(d, a[0], create=True)
        p["costs"].append({"ts": now(), "usd": float(a[1]), "what": " ".join(a[2:])})
        save(d)
        print(f"recorded {usd(float(a[1]))}; project total {usd(sum(c['usd'] for c in p['costs']))}")
        return

    if cmd == "cap":
        # One yes for all the rounds of R1, with a ceiling: apps.sh refuses a round that
        # would take the R1 spend over it, before any call, so the rounds need no yes each.
        if len(a) < 2 or a[1] != "r1":
            sys.exit("usage: state.py cap <project> r1 [usd]")
        d = load()
        p = project(d, a[0], create=len(a) > 2)
        caps = p.setdefault("caps", {})
        if len(a) > 2:
            try:
                val = float(a[2])
            except ValueError:
                sys.exit(f"cap must be a number, got '{a[2]}'")
            caps["r1"] = {"usd": val, "ts": now()}
            save(d)
            print(f"R1 cap {usd(val)}")
            return
        spent = sum(c["usd"] for c in p.get("costs", []) if str(c.get("what", "")).startswith("R1 "))
        cap = caps.get("r1", {}).get("usd")
        print(f"{'none' if cap is None else cap}\t{spent:.4f}")
        return

    sys.exit(f"unknown command '{cmd}'\n{__doc__}")


if __name__ == "__main__":
    # One command at a time: two research scripts may run at once (rule 13), and both
    # record their spend here. Without the lock, one load-change-save can undo the other.
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE + ".lock", "a") as _lock:
        fcntl.flock(_lock, fcntl.LOCK_EX)
        main()
