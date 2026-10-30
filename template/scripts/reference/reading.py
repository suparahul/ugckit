#!/usr/bin/env python3
"""The reading of a reference video: the recreation route's first step (reference-read).

A Kind: video row of production/PLAN.md with Recreate (close or structure) names a
reference post in its Source. scripts/reference/read.sh measures it into one folder,
apps/<slug>/niche/video/readings/<key>/, the agent watches and reconciles it, and writes
reading.json there: the source, the measured shots and pace, and the classification on
the brain (one of the twelve hook jobs, one of the eight recipes, or a local candidate).
video-plan takes it as the brief's source. Free and local; nothing here calls a network.

    reading.py key <source>                    the reading key of a post folder, a URL or a file
    reading.py dir <slug> <key>                the reading folder
    reading.py check <reading.json>            check it; write reading.check.json beside it (the
                                               Atlas reads it); exit 1 when it fails
    reading.py recipes                         the brain's hook jobs and recipes, with their slots
    reading.py candidate <reading.json>        add its local candidate to the app's overlay
                                               (apps/<slug>/niche/video/patterns.json), as a
                                               candidate: one video never makes a recipe
    reading.py legacy                          the projects of the recreation stages from before
                                               (pipeline/00-source … 07-composite) and what each
                                               can become; the open notes of feedback.jsonl
    reading.py attach <project> <video_id>     an old composite that belongs to a studio post:
                                               shown on that post in the studio, as a video made
                                               outside the pipeline (final/delivery.json with
                                               manual_display_entry). Copies; never moves or
                                               approves. A composite with no studio post is
                                               only listed by legacy: nothing is made for it.

The tolerance of a close copy (the plan, D12): a beat time within 0.25 s, the pace within
15 %. A miss is a note in video_plan.py, never a refusal.
"""
import glob, hashlib, json, os, re, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATTERNS = os.path.join(ROOT, "brain", "video-patterns.json")
CUT_TOL_S = 0.25
PACE_TOL = 0.15
MODES = ("close", "structure")
LEGACY = ["00-source", "01-objective", "02-watching", "03-verbatim", "04-breakdown", "05-prompt",
          "06-generated", "07-composite"]


def load(p):
    with open(p) as f:
        return json.load(f)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def key_of(source):
    """<platform>-<post_id> for a post (a TikTok or Instagram URL, a post folder), else
    file-<sha256 first 12> for a file on disk; None when neither."""
    s = str(source).strip().strip("`")
    m = re.search(r"tiktok\.com/@[^/]+/(?:video|photo)/(\d+)", s)
    if m:
        return f"tiktok-{m.group(1)}"
    m = re.search(r"instagram\.com/(?:[^/]+/)?(?:reel|reels|p)/([A-Za-z0-9_-]+)", s)
    if m:
        return f"instagram-{m.group(1)}"
    p = s if os.path.isabs(s) else os.path.join(ROOT, s)
    if os.path.isdir(p):
        pj = os.path.join(p, "post.json")
        plat = (load(pj).get("platform") if os.path.exists(pj) else None) or "tiktok"
        return f"{plat}-{os.path.basename(os.path.normpath(p))}"
    if os.path.isfile(p):
        return f"file-{sha256_file(p)[:12]}"
    return None


def reading_dir(slug, key):
    return os.path.join(ROOT, "apps", slug, "niche", "video", "readings", key)


def taxonomy(slug=None):
    """The brain's patterns, plus the app's local candidates (ids local:<slug>:<id>)."""
    t = load(PATTERNS)
    pats = list(t["patterns"])
    local = os.path.join(ROOT, "apps", slug, "niche", "video", "patterns.json") if slug else None
    if local and os.path.exists(local):
        pats += [p for p in load(local).get("patterns") or [] if str(p.get("id", "")).startswith("local:")]
    t["_by_id"] = {p["id"]: p for p in pats}
    return t


# -------------------------------------------------------------------------- the check
def check(reading, path=None):
    """(problems, notes) of one reading.json."""
    bad, notes = [], []
    slug = reading.get("app")
    t = taxonomy(slug)
    if reading.get("reading_version") != 1:
        bad.append("reading_version is 1")
    key = reading.get("key")
    if path and key != os.path.basename(os.path.dirname(os.path.abspath(path))):
        bad.append(f"key {key!r} is not the name of the reading folder")
    src = reading.get("source") or {}
    if src.get("origin") not in ("research", "niche", "file"):
        bad.append("source.origin is research, niche or file")
    rng = src.get("range_s")
    if not (isinstance(rng, list) and len(rng) == 2 and all(num(x) for x in rng) and rng[1] > rng[0]):
        bad.append("source.range_s is [start, end] in seconds")
    if path:
        d = os.path.dirname(os.path.abspath(path))
        if not os.path.exists(os.path.join(d, "seg.mp4")):
            bad.append("no seg.mp4 in the reading folder: run scripts/reference/read.sh")
        if not os.path.exists(os.path.join(d, "breakdown.md")):
            bad.append("no breakdown.md: the reconciliation of the cuts, the report and the transcript")
        if not os.path.exists(os.path.join(d, "analysis.md")):
            notes.append("no analysis.md: the watching layer did not run (scripts/reference/watch.sh)")
    me = reading.get("measured") or {}
    dur = me.get("duration_s")
    if not num(dur) or dur <= 0:
        bad.append("measured.duration_s is the segment's length")
    shots = me.get("shots") or []
    if not shots:
        bad.append("measured.shots lists each shot with its times, framing and camera")
    last = 0.0
    for s in shots:
        if not (num(s.get("start_s")) and num(s.get("end_s")) and s["end_s"] > s["start_s"]):
            bad.append(f"shot {s.get('id')}: start_s and end_s")
            continue
        if s["start_s"] < last - 0.05:
            bad.append(f"shot {s.get('id')} overlaps the shot before it")
        last = s["end_s"]
        if not s.get("camera"):
            notes.append(f"shot {s.get('id')}: no camera (static, push_in, handheld, pan, cut_in)")
    sp = me.get("speech") or {}
    if not num(sp.get("wpm")):
        notes.append("measured.speech.wpm is missing: a silent reference, or transcribe.sh did not run")
    c = reading.get("classification") or {}
    hook = c.get("hook") or {}
    hp = t["_by_id"].get(hook.get("job_id"))
    if not hp or hp.get("kind") != "hook":
        bad.append(f"classification.hook.job_id {hook.get('job_id')!r} is not one of the twelve hook jobs")
    if hook.get("channel") not in t["slots"]["hook_channel"]:
        bad.append(f"classification.hook.channel {hook.get('channel')!r}; one of {t['slots']['hook_channel']}")
    fit = c.get("fit")
    rid = c.get("recipe_id")
    if fit == "recipe":
        rp = t["_by_id"].get(rid)
        if not rp or rp.get("kind") != "recipe" or str(rid).startswith("local:"):
            bad.append(f"classification.recipe_id {rid!r} is not one of the eight recipes")
    elif fit == "local_candidate":
        lc = c.get("local_candidate") or {}
        if not re.fullmatch(rf"local:{re.escape(str(slug))}:[a-z0-9_]+", str(lc.get("id", ""))):
            bad.append(f"local_candidate.id is local:{slug}:<id>")
        if not lc.get("why_no_recipe_fits"):
            bad.append("local_candidate.why_no_recipe_fits says why none of the eight recipes fits")
        if rid not in (None, lc.get("id")):
            bad.append("a local candidate's recipe_id is its own id, or null")
    else:
        bad.append("classification.fit is recipe or local_candidate")
    beats = c.get("beats") or []
    if not beats:
        bad.append("classification.beats: each beat with its role and its real times")
    last = 0.0
    roles = [p.get("role") for p in ((t["_by_id"].get(rid) or {}).get("slots") or [])] if fit == "recipe" else []
    for b in beats:
        if not (num(b.get("start_s")) and num(b.get("end_s")) and b["end_s"] > b["start_s"]):
            bad.append(f"beat {b.get('role')}: start_s and end_s")
            continue
        if b["start_s"] < last - 0.05:
            bad.append(f"beat {b.get('role')} overlaps the beat before it")
        last = b["end_s"]
        if roles and b.get("role") not in roles:
            bad.append(f"beat role {b.get('role')!r} is not a role of {rid} ({', '.join(roles)})")
    if num(dur) and beats and num(beats[-1].get("end_s")) and beats[-1]["end_s"] > dur + 0.1:
        bad.append("the beats run past the segment's length")
    if not reading.get("limits"):
        bad.append("limits: the length, the pace and the tolerances a close copy keeps")
    return bad, notes


def write_check(path):
    reading = load(path)
    bad, notes = check(reading, path)
    out = {"ok": not bad, "sha256": sha256_file(path), "problems": bad, "notes": notes,
           "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    tmp = os.path.join(os.path.dirname(os.path.abspath(path)), ".reading.check.json.tmp")
    with open(tmp, "w") as f:
        json.dump(out, f, indent=2)
    os.replace(tmp, os.path.join(os.path.dirname(os.path.abspath(path)), "reading.check.json"))
    return out


# -------------------------------------------------------------------------- planning helpers
def compare(plan, reading, mode):
    """Notes for a plan against its reading. In a close copy the beat times and the pace are
    pinned (within CUT_TOL_S and PACE_TOL); in a structure copy, the beat roles and their order."""
    notes = []
    rb = (reading.get("classification") or {}).get("beats") or []
    pb = plan.get("beats") or []
    roles_r = [b.get("role") for b in rb]
    roles_p = [b.get("role") for b in pb]
    if roles_p[:len(roles_r)] != roles_r and [r for r in roles_p if r in roles_r] != roles_r:
        notes.append(f"the beats' roles {roles_p} do not keep the reference's order {roles_r}")
    if mode == "close":
        for i, (r, p) in enumerate(zip(rb, pb)):
            for k in ("start_s", "end_s"):
                if num(r.get(k)) and num(p.get(k)) and abs(r[k] - p[k]) > CUT_TOL_S:
                    notes.append(f"beat {p.get('id')}: {k} {p[k]:g} s; the reference's is {r[k]:g} s "
                                 f"(a close copy keeps it within {CUT_TOL_S:g} s)")
        if len(pb) != len(rb):
            notes.append(f"{len(pb)} beats; the reference has {len(rb)} (a close copy keeps the count)")
        wpm = (((reading.get("limits") or {}).get("pace")) or {}).get("wpm")
        for p in pb:
            pw = (p.get("delivery_pace") or {}).get("wpm")
            if num(wpm) and num(pw) and abs(pw - wpm) > PACE_TOL * wpm:
                notes.append(f"beat {p.get('id')}: pace {pw:g} wpm; the reference speaks at {wpm:g} wpm "
                             f"(a close copy keeps it within {round(PACE_TOL * 100)} %)")
        ln = (reading.get("limits") or {}).get("length_s")
        have = (plan.get("format") or {}).get("length_s")
        if num(ln) and num(have) and abs(ln - have) > CUT_TOL_S:
            notes.append(f"the length is {have:g} s; the reference's is {ln:g} s")
    return notes


def check_reference(ref, slug, out_no, out_note, plan=None):
    """The plan's or the brief's reference block: {key, reading, sha256, mode}. out_no and
    out_note take one message each."""
    if not isinstance(ref, dict):
        out_no("reference is {key, reading, sha256, mode}")
        return None
    if ref.get("mode") not in MODES:
        out_no(f"reference.mode {ref.get('mode')!r}; close (a close copy) or structure")
    rel = ref.get("reading") or ""
    want = os.path.join("apps", str(slug), "niche", "video", "readings")
    if not str(rel).startswith(want + "/") or not str(rel).endswith("/reading.json"):
        out_no(f"reference.reading is {want}/<key>/reading.json")
        return None
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        out_no(f"reference.reading {rel} does not exist: read the reference first (reference-read)")
        return None
    reading = load(p)
    if ref.get("key") and ref["key"] != reading.get("key"):
        out_no(f"reference.key {ref['key']!r} is not the reading's {reading.get('key')!r}")
    if ref.get("sha256") and ref["sha256"] != sha256_file(p):
        out_no("the reading changed after it was pinned: read it again into the plan (video_plan.py pin)")
    ck = os.path.join(os.path.dirname(p), "reading.check.json")
    cj = load(ck) if os.path.exists(ck) else {}
    if not cj.get("ok") or cj.get("sha256") != sha256_file(p):
        out_no("the reading is not checked as it is now: reading.py check " + rel)
    if plan is not None:
        for n in compare(plan, reading, ref.get("mode")):
            out_note(n)
    return reading


# -------------------------------------------------------------------------- the local candidate
def add_candidate(path):
    reading = load(path)
    c = reading.get("classification") or {}
    lc = c.get("local_candidate") or {}
    if c.get("fit") != "local_candidate" or not lc.get("id"):
        sys.exit("this reading fits a recipe; there is no local candidate to add")
    slug = reading.get("app")
    over = os.path.join(ROOT, "apps", slug, "niche", "video", "patterns.json")
    brain = load(PATTERNS)
    d = load(over) if os.path.exists(over) else {"schema_version": brain.get("schema_version"),
                                                  "taxonomy_version": brain.get("taxonomy_version"),
                                                  "patterns": []}
    have = {p.get("id"): p for p in d["patterns"]}
    p = have.get(lc["id"]) or {"id": lc["id"], "kind": "recipe", "definition": lc.get("definition"),
                               "slots": [{"role": b.get("role"), "required": True}
                                         for b in c.get("beats") or []],
                               "allowed_formats": [c.get("filming_format")] if c.get("filming_format") else [],
                               "allowed_lanes": [c.get("lane")] if c.get("lane") else [],
                               "constraints": [], "aliases": [], "evidence_ids": [],
                               "scope": "niche", "status": "candidate", "capability": "runnable",
                               "requires": [], "why_no_recipe_fits": lc.get("why_no_recipe_fits")}
    if reading.get("key") not in p["evidence_ids"]:
        p["evidence_ids"].append(reading["key"])
    if lc["id"] not in have:
        d["patterns"].append(p)
    os.makedirs(os.path.dirname(over), exist_ok=True)
    with open(over, "w") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"{lc['id']}: a candidate in {os.path.relpath(over, ROOT)}, evidence {', '.join(p['evidence_ids'])}. "
          "A video planned on it is an experiment; it is never written into brain/.")


# -------------------------------------------------------------------------- the old projects
def legacy():
    pipe = os.path.join(ROOT, "pipeline")
    names = sorted({os.path.basename(p) for d in LEGACY for p in glob.glob(os.path.join(pipe, d, "*"))
                    if os.path.isdir(p)})
    if not names:
        print("no projects of the recreation stages from before")
    for n in names:
        has = {d: sorted(os.listdir(os.path.join(pipe, d, n))) for d in LEGACY
               if os.path.isdir(os.path.join(pipe, d, n))}
        what, can = [], []
        if any(f.startswith(("reference", "seg")) and f.endswith(".mp4") for f in has.get("00-source", [])):
            what.append("a reference")
            can.append(f"read it: scripts/reference/read.sh <slug> pipeline/00-source/{n}/reference.mp4")
        if "transcript.txt" in has.get("03-verbatim", []):
            what.append("a transcript")
        if "breakdown.md" in has.get("04-breakdown", []):
            what.append("a breakdown")
        if "prompt.txt" in has.get("05-prompt", []):
            what.append("a prompt")
            can.append("its words and shot times are notes for video-script")
        if "insert.json" in has.get("05-prompt", []):
            what.append("an insert.json")
            can.append("its screen recording goes into the screen library (the screens skill)")
        if "refs.json" in has.get("05-prompt", []):
            what.append("refs.json (the referenced flow)")
        if any(f.endswith(".mp4") for f in has.get("06-generated", [])):
            what.append("a plate")
        if any(f.endswith(".mp4") for f in has.get("07-composite", [])):
            post, vids = composite_post(n)
            if vids and len(vids) == 1:
                what.append(f"a composite of the studio post files/{post}")
                can.append(f"attach it to that post: scripts/reference/reading.py attach {n} {vids[0]}")
            elif post:
                what.append(f"a composite of files/{post} (no single studio video names it"
                            f"{': ' + ', '.join(vids) if vids else ''})")
            else:
                what.append("a composite with no studio post (listed only)")
        print(f"{n}: {', '.join(what) or 'empty folders'}")
        for c in can or ["an archive: nothing to make again"]:
            print(f"    → {c}")
    fb = os.path.join(pipe, "state", "feedback.jsonl")
    if os.path.exists(fb):
        rows = [json.loads(l) for l in open(fb) if l.strip()]
        done = {r.get("id") for r in rows if r.get("status") == "done"}
        open_ = [r for r in rows if r.get("status") == "open" and r.get("id") not in done]
        if open_:
            print(f"\nopen notes in pipeline/state/feedback.jsonl ({len(open_)}):")
            for r in open_:
                print(f"  {r.get('project')} · {r.get('stage')}: {r.get('note')}")


def composite_post(project):
    """The studio post an old composite belongs to: insert.json's source is a file under
    apps/<slug>/production/files/<post>/; the post's video is the one pipeline/character/<id>
    named on a PLAN.md row of that date and handle. ("<post>" or None, [video ids])."""
    ins = os.path.join(ROOT, "pipeline", "05-prompt", project, "insert.json")
    src = (load(ins).get("source") or "") if os.path.exists(ins) else ""
    m = re.match(r"apps/([^/]+)/production/files/(\d{4})-(\d\d-\d\d)-([^/]+)-(\d+)/", src)
    if not m:
        return None, []
    slug, _, day, handle, _ = m.groups()
    post = src.split("/")[4]
    plan = os.path.join(ROOT, "apps", slug, "production", "PLAN.md")
    rows = [l for l in open(plan, encoding="utf-8")] if os.path.exists(plan) else []
    rows = [l for l in rows if re.match(rf"\|[^|]*\|\s*{day}\s*\|\s*{re.escape(handle)}\s*\|", l)]
    ids = [os.path.basename(d) for d in glob.glob(os.path.join(ROOT, "pipeline", "character", "*")) if os.path.isdir(d)]
    return post, sorted({i for i in ids for l in rows if re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", l)})


def attach(project, video):
    """Show an old composite on its studio post: final/<video>.mp4 and delivery.json with
    manual_display_entry, approved null. Copies the file; refuses when the video has a final."""
    import shutil
    files = sorted(glob.glob(os.path.join(ROOT, "pipeline", "07-composite", project, "*.mp4")))
    if not files:
        sys.exit(f"no composite in pipeline/07-composite/{project}")
    post, vids = composite_post(project)
    if video not in vids:
        sys.exit(f"{video} is not the studio video of {project}'s post ({post or 'none'}: {', '.join(vids) or 'no row'})")
    fd = os.path.join(ROOT, "pipeline", "character", video, "final")
    if os.path.exists(os.path.join(fd, "delivery.json")) or os.path.exists(os.path.join(fd, f"{video}.mp4")):
        sys.exit(f"pipeline/character/{video}/final already holds a file; nothing changed")
    src = files[-1]
    os.makedirs(fd, exist_ok=True)
    dst = os.path.join(fd, f"{video}.mp4")
    shutil.copy2(src, dst)
    dur = None
    try:
        import subprocess
        dur = round(float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                          "csv=p=0", dst], capture_output=True, text=True).stdout.strip()), 2)
    except (OSError, ValueError):
        pass
    rel = lambda x: os.path.relpath(x, ROOT)
    d = {"manual_display_entry": True,
         "note": (f"MANUAL DISPLAY ENTRY, not a kit delivery: the composite of the old recreation project "
                  f"{project}, attached to its studio post (files/{post}) so the studio shows it. No gate C ran; "
                  f"nothing is approved or sent. The original stays in {rel(os.path.dirname(src))}. "
                  f"Undo: delete pipeline/character/{video}/final."),
         "video_id": video, "file": rel(dst), "source": rel(src), "post": post,
         "sha256": sha256_file(dst), "duration_s": dur, "approved": None,
         "delivered": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(os.path.getmtime(src)))}
    with open(os.path.join(fd, "delivery.json"), "w") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"{project}: attached to {video} (files/{post}) as {rel(dst)}; nothing approved")


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "key" and a:
        k = key_of(a[0])
        if not k:
            sys.exit(f"no reading key for {a[0]!r}: a TikTok or Instagram post URL, a post folder or a file")
        print(k)
    elif cmd == "dir" and len(a) == 2:
        print(os.path.relpath(reading_dir(a[0], a[1]), ROOT))
    elif cmd == "check" and a:
        out = write_check(a[0])
        for m in out["problems"]:
            print(f"  ✗ {m}")
        for m in out["notes"]:
            print(f"  ! {m}")
        print(f"{'ok' if out['ok'] else 'not ok'}: {a[0]} (sha256 {out['sha256'][:12]}…)")
        sys.exit(0 if out["ok"] else 1)
    elif cmd == "recipes":
        t = taxonomy()
        for kind in ("hook", "recipe"):
            print(f"{kind}s:")
            for p in t["patterns"]:
                if p["kind"] == kind:
                    slots = [s["role"] if isinstance(s, dict) else s for s in p.get("slots") or []]
                    print(f"  {p['id']:<20} {p.get('definition')}  [{', '.join(slots)}]")
    elif cmd == "candidate" and a:
        add_candidate(a[0])
    elif cmd == "legacy":
        legacy()
    elif cmd == "attach" and len(a) == 2:
        attach(a[0], a[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
