#!/usr/bin/env python3
"""Offline tests of the recreation route's read (the reference-read skill) and of what
planning, Supagen and the state do with it. Nothing is generated, nothing is sent.

    python3 tests/reference-read/run.py [--venv DIR]

Builds a scratch workspace from template/ (scripts, brain, docs), makes a small reference
video with ffmpeg (two shots, a hard cut at 3 s), and checks:
  - read.sh: a photo post and a file with no video stream are refused (rules 10 and 14);
    a research post is read into apps/<slug>/niche/video/readings/<key>/ (segment, cuts,
    contact sheets, manifest, source.json; with --venv, the transcript and the pace too)
  - reading.py: the key of a URL, a post folder and a file; check (a good reading, a recipe
    that is not one of the eight, a local candidate); candidate (the app's overlay);
    legacy (the projects of the recreation stages from before)
  - video_plan.py: a local candidate is a recipe of this app only; a close copy notes a
    beat that drifts; a reference changed after its check is refused
  - supagen.py: need --reading, the old --recreation flag, intent read:<key>
  - state.py: a stage of the recreation path from before is refused
--venv names a Python environment with faster-whisper; it is linked as the workspace's
.venv for transcribe.sh. Without it the reference is silent. Exit 1 when any expectation fails.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "template")
VENV = sys.argv[sys.argv.index("--venv") + 1] if "--venv" in sys.argv else None
WS = tempfile.mkdtemp(prefix="ugckit-read-")
PY = sys.executable
RESULTS = []
SLUG = "catwise"


def p(*parts):
    return os.path.join(WS, *parts)


def run(cmd):
    r = subprocess.run(cmd, cwd=WS, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def expect(label, cmd, ok=True, contains=None):
    code, out = run(cmd)
    good = (code == 0) == ok and (contains is None or contains in out)
    RESULTS.append((label, good))
    print(f"{'PASS' if good else 'FAIL'}  {label}")
    if not good:
        print("      " + "\n      ".join(out.strip().splitlines()[-8:]))
    return out


def check(label, ok, detail=""):
    RESULTS.append((label, ok))
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  ({detail})" if detail and not ok else ""))


def wj(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(d, open(path, "w"), indent=2)


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


def build():
    for d in ("scripts", "brain", "docs"):
        shutil.copytree(os.path.join(TEMPLATE, d), p(d), ignore=shutil.ignore_patterns("__pycache__"))
    wj(p("pipeline", "state", "pipeline.json"), {"version": 1, "projects": {}, "setup": {"status": "done"}})
    if VENV:
        os.symlink(os.path.abspath(VENV), p(".venv"))
    post = p("research", "cats", "catwise-rival", "y", "7001")
    os.makedirs(post)
    audio = ["-f", "lavfi", "-i", "sine=frequency=330:duration=6"] if VENV else []
    a1 = ["-map", "0:v", "-map", "1:a", "-c:a", "aac"] if VENV else ["-an"]
    ff("-f", "lavfi", "-i", "testsrc2=size=540x960:rate=30:duration=3",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", p("a.mp4"))
    ff("-f", "lavfi", "-i", "smptebars=size=540x960:rate=30:duration=3",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", p("b.mp4"))
    open(p("list.txt"), "w").write(f"file '{p('a.mp4')}'\nfile '{p('b.mp4')}'\n")
    ff("-f", "concat", "-safe", "0", "-i", p("list.txt"), "-c", "copy", p("ab.mp4"))
    ff("-i", p("ab.mp4"), *audio, *a1, "-c:v", "copy", "-shortest", os.path.join(post, "video.mp4"))
    photo = p("research", "cats", "catwise-rival", "y", "7002")
    os.makedirs(photo)
    wj(p("research", "cats", "catwise-rival", "y", "posts.json"),
       [{"id": "7001", "images": []}, {"id": "7002", "images": ["https://x/1.jpg", "https://x/2.jpg"]}])
    ff("-f", "lavfi", "-i", "sine=frequency=440:duration=2", p("sound.mp4"))


def reading(key, fit="recipe", recipe="discovery_demo", beats=None):
    beats = beats or [
        {"role": "attention", "start_s": 0, "end_s": 3.0, "shot_ids": ["s1"], "words": None, "action": "a face",
         "product_seen": False},
        {"role": "use_reveal", "start_s": 3.0, "end_s": 5.0, "shot_ids": ["s2"], "words": "look", "action": "the app",
         "product_seen": True},
        {"role": "result", "start_s": 5.0, "end_s": 6.0, "shot_ids": ["s2"], "words": "done", "action": "a smile",
         "product_seen": False}]
    c = {"lane": "discovery", "filming_format": "hook_to_demo",
         "hook": {"job_id": "discovery_regret", "channel": "text_visual", "fill": {}, "spoken_verbatim": None,
                  "overlay_verbatim": "and I'm JUST NOW finding this??"},
         "recipe_id": recipe, "fit": fit, "local_candidate": None, "beats": beats,
         "product": {"role": "story_solution", "timing": "middle"}, "conflicts": []}
    if fit == "local_candidate":
        c["local_candidate"] = {"id": f"local:{SLUG}:split_verdict", "definition": "two verdicts side by side",
                                "why_no_recipe_fits": "no recipe holds two parallel verdicts"}
        c["recipe_id"] = c["local_candidate"]["id"]
        for b in c["beats"]:
            b["role"] = {"attention": "setup", "use_reveal": "verdict_a", "result": "verdict_b"}[b["role"]]
    return {"reading_version": 1, "key": key, "app": SLUG,
            "source": {"origin": "research", "platform": "tiktok", "post_id": "7001", "handle": "@y",
                       "range_s": [0, 6.0]},
            "measured": {"duration_s": 6.0, "fps": 30, "resolution": "540x960",
                         "cuts": [{"t": 3.0, "band": "hard", "kept": True}],
                         "shots": [{"id": "s1", "start_s": 0, "end_s": 3.0, "framing": "face", "camera": "static"},
                                   {"id": "s2", "start_s": 3.0, "end_s": 6.0, "framing": "phone", "camera": "handheld"}],
                         "speech": {"wpm": 180, "longest_pause_s": 0.4}, "overlays": []},
            "classification": c,
            "limits": {"length_s": 6.0, "pace": {"wpm": 180, "longest_pause_s": 0.4}, "cut_tolerance_s": 0.25,
                       "pace_tolerance": 0.15},
            "limitations": []}


def main():
    build()
    rd = ["bash", p("scripts", "reference", "read.sh"), SLUG]
    rp = [PY, p("scripts", "reference", "reading.py")]
    # read.sh: the refusals, then a real read.
    expect("read.sh refuses a photo post (rule 10)", rd + ["research/cats/catwise-rival/y/7002"], ok=False,
           contains="is a photo post")
    expect("read.sh refuses a file with no video stream (rule 14)", rd + ["sound.mp4"], ok=False,
           contains="has no video stream")
    expect("read.sh reads a research post", rd + ["research/cats/catwise-rival/y/7001"],
           contains="readings/tiktok-7001")
    d = p("apps", SLUG, "niche", "video", "readings", "tiktok-7001")
    have = {f: os.path.exists(os.path.join(d, f)) for f in
            ("seg.mp4", "manifest.json", "cuts-hard.txt", "sheets/sheet_01.png", "source.json")}
    check("the reading folder holds the segment, the manifest, the cuts, the sheets, source.json",
          all(have.values()), str(have))
    cuts = [float(x) for x in open(os.path.join(d, "cuts-hard.txt")).read().split()] if have["cuts-hard.txt"] else []
    check("the hard cut at 3 s is measured", any(abs(c - 3.0) < 0.1 for c in cuts), str(cuts))
    src = json.load(open(os.path.join(d, "source.json"))) if have["source.json"] else {}
    check("source.json: research, the post, its sha256, the range",
          src.get("origin") == "research" and src.get("post_id") == "7001" and len(src.get("sha256", "")) == 64
          and src.get("range_s", [0, 0])[1] > 5.9, str(src))
    if VENV:
        check("with audio: the transcript and the pace", os.path.exists(os.path.join(d, "prosody.txt")))
    # reading.py key
    for label, arg, want in [("a TikTok URL", "https://www.tiktok.com/@y/video/7512345678", "tiktok-7512345678"),
                             ("an Instagram reel", "https://www.instagram.com/reel/AbC_1/", "instagram-AbC_1"),
                             ("a post folder", "research/cats/catwise-rival/y/7001", "tiktok-7001")]:
        expect(f"reading.py key of {label}", rp + ["key", arg], contains=want)
    expect("reading.py key of a file", rp + ["key", "sound.mp4"], contains="file-")
    # reading.py check
    rj_ = os.path.join(d, "reading.json")
    open(os.path.join(d, "breakdown.md"), "w").write("# Breakdown\n")
    wj(rj_, reading("tiktok-7001"))
    expect("reading.py check: a good reading", rp + ["check", rj_], contains="ok:")
    ck = json.load(open(os.path.join(d, "reading.check.json")))
    check("reading.check.json carries the sha256 of the reading it checked",
          ck.get("ok") is True and ck.get("sha256") == hashlib.sha256(open(rj_, "rb").read()).hexdigest())
    check("no analysis.md is a note, not a failure", any("analysis.md" in n for n in ck.get("notes", [])))
    bad = reading("tiktok-7001", recipe="pitch_proof")
    wj(rj_, bad)
    expect("reading.py check refuses beat roles that are not the recipe's", rp + ["check", rj_], ok=False,
           contains="is not a role of pitch_proof")
    wj(rj_, reading("tiktok-7001", recipe="viral_loop"))
    expect("reading.py check refuses a recipe that is not one of the eight", rp + ["check", rj_], ok=False,
           contains="is not one of the eight recipes")
    wj(rj_, reading("tiktok-0000"))
    expect("reading.py check refuses a key that is not the folder's", rp + ["check", rj_], ok=False,
           contains="is not the name of the reading folder")
    # A local candidate: the overlay, never the brain.
    brain_before = open(p("brain", "video-patterns.json"), "rb").read()
    wj(rj_, reading("tiktok-7001", fit="local_candidate"))
    expect("reading.py check: a local candidate", rp + ["check", rj_], contains="ok:")
    expect("reading.py candidate adds it to the app's overlay", rp + ["candidate", rj_],
           contains=f"local:{SLUG}:split_verdict")
    over = json.load(open(p("apps", SLUG, "niche", "video", "patterns.json")))
    pat = {x["id"]: x for x in over["patterns"]}.get(f"local:{SLUG}:split_verdict") or {}
    check("the candidate: status candidate, its evidence the reading", pat.get("status") == "candidate"
          and pat.get("evidence_ids") == ["tiktok-7001"], str(pat))
    check("the brain is unchanged", open(p("brain", "video-patterns.json"), "rb").read() == brain_before)
    sys.path.insert(0, p("scripts", "planning"))
    import video_plan
    check("video_plan.taxonomy: the local candidate is a recipe of this app",
          f"local:{SLUG}:split_verdict" in video_plan.taxonomy(SLUG)["_by_id"])
    check("video_plan.taxonomy: and of no other app", f"local:{SLUG}:split_verdict" not in video_plan.taxonomy("other")["_by_id"])
    # A close copy against its reading.
    wj(rj_, reading("tiktok-7001"))
    run(rp + ["check", rj_])
    import reading as reading_mod
    rel = os.path.relpath(rj_, WS)
    sha = hashlib.sha256(open(rj_, "rb").read()).hexdigest()
    ref = {"key": "tiktok-7001", "reading": rel, "sha256": sha, "mode": "close"}
    plan = {"format": {"length_s": 6.0}, "beats": [
        {"id": "b1", "role": "attention", "start_s": 0, "end_s": 3.1, "delivery_pace": {"wpm": 185}},
        {"id": "b2", "role": "use_reveal", "start_s": 3.1, "end_s": 5.0},
        {"id": "b3", "role": "result", "start_s": 5.0, "end_s": 6.0}]}
    no, notes = [], []
    reading_mod.check_reference(ref, SLUG, no.append, notes.append, plan)
    check("a close copy within 0.25 s and 15 %: no note", not no and not notes, f"{no} {notes}")
    plan["beats"][0]["end_s"] = plan["beats"][1]["start_s"] = 3.6
    plan["beats"][0]["delivery_pace"] = {"wpm": 240}
    no, notes = [], []
    reading_mod.check_reference(ref, SLUG, no.append, notes.append, plan)
    check("a close copy that drifts: a note per beat time and pace, never a refusal",
          not no and any("end_s 3.6" in n for n in notes) and any("240 wpm" in n for n in notes), f"{no} {notes}")
    no, notes = [], []
    reading_mod.check_reference(dict(ref, mode="structure"), SLUG, no.append, notes.append, plan)
    check("a structure copy keeps the order only", not no and not notes, f"{no} {notes}")
    open(rj_, "a").write("\n")
    no = []
    reading_mod.check_reference(ref, SLUG, no.append, lambda m: None)
    check("a reading changed after the pin and the check is refused",
          any("changed after it was pinned" in m for m in no) and any("not checked" in m for m in no), str(no))
    # Supagen and the state.
    sg = [PY, p("scripts", "supagen.py")]
    expect("supagen.py need --reading names the watching layer", sg + ["need", "--reading"],
           contains="video-watching-layer")
    expect("supagen.py need --recreation names the new commands", sg + ["need", "--recreation"], ok=False,
           contains="need --reading")
    expect("supagen.py intent read:<key>", sg + ["intent", "read:tiktok-7001"], contains="intent read:tiktok-7001")
    expect("supagen.py check --reading fails before Supagen is set up", sg + ["check", "--reading"], ok=False,
           contains="video-watching-layer")
    st = [PY, p("scripts", "state.py")]
    run(st + ["init", "cats"])
    expect("state.py refuses a stage of the recreation path from before", st + ["set", "cats", "script", "done"],
           ok=False, contains="a recreation is a planned video now")
    # The projects of the recreation stages from before.
    os.makedirs(p("pipeline", "05-prompt", "old-one"))
    open(p("pipeline", "05-prompt", "old-one", "prompt.txt"), "w").write("words")
    open(p("pipeline", "05-prompt", "old-one", "insert.json"), "w").write("{}")
    expect("reading.py legacy lists an old project and what it can become", rp + ["legacy"],
           contains="old-one: a prompt, an insert.json")
    # An old composite: attached to its studio post when insert.json names one, else listed only.
    vid = "maya-2026-10-14-reaction-x"
    os.makedirs(p("pipeline", "character", vid))
    wj(p("pipeline", "character", vid, "video.json"), {"segments": []})
    os.makedirs(p("apps", SLUG, "production"), exist_ok=True)
    open(p("apps", SLUG, "production", "PLAN.md"), "w").write(
        "| W | Date | Handle | Slot | Idea |\n|---|---|---|---|---|\n"
        f"| 29 | 10-14 | maya | AM | a slideshow |\n| 29 | 10-14 | maya | MID | Reaction: video-plan reaction, {vid} |\n")
    for n, src in (("hand-3", f"apps/{SLUG}/production/files/2026-10-14-maya-3/demo.mp4"), ("loose-1", "elsewhere/demo.mp4")):
        os.makedirs(p("pipeline", "07-composite", n))
        shutil.copy(p("a.mp4"), p("pipeline", "07-composite", n, f"{n}-composite-20261015-005808.mp4"))
        wj(p("pipeline", "05-prompt", n, "insert.json"), {"source": src})
    out = expect("reading.py legacy: a composite of a studio post is offered to that post", rp + ["legacy"],
                 contains=f"attach hand-3 {vid}")
    check("reading.py legacy: a composite with no studio post is listed only", "loose-1: an insert.json, a composite with no "
          "studio post (listed only)" in out, out[-400:])
    expect("reading.py attach refuses a video that is not the post's", rp + ["attach", "hand-3", "other-video"], ok=False,
           contains="is not the studio video")
    expect("reading.py attach shows the composite on its post", rp + ["attach", "hand-3", vid], contains="nothing approved")
    d = json.load(open(p("pipeline", "character", vid, "final", "delivery.json")))
    check("attach: a hand entry, nothing approved, the original kept",
          d.get("manual_display_entry") is True and d.get("approved") is None and d.get("post") == "2026-10-14-maya-3"
          and os.path.exists(p("pipeline", "07-composite", "hand-3", "hand-3-composite-20261015-005808.mp4"))
          and os.path.exists(p("pipeline", "character", vid, "final", f"{vid}.mp4")), json.dumps(d)[:300])
    expect("reading.py attach never overwrites a final", rp + ["attach", "hand-3", vid], ok=False, contains="already holds")
    failed = [l for l, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)} of {len(RESULTS)} expectations met" +
          (f"; failed: {len(failed)}" if failed else ""))
    shutil.rmtree(WS, ignore_errors=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
