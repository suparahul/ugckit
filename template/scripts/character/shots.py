#!/usr/bin/env python3
"""P1 helper of the character pipeline (the `character-shots` skill). Free; no generation.

    shots.py check <video>              the locked plan and its pinned characters, before P1
    shots.py validate <video>           video.json and the shot files against the plan
    shots.py refs <video> [segment]     write segments/<seg>/refs.json (and insert.json for a
                                        phone segment) from the shot files
    shots.py job <video> [--only a,b]   write keyframes/keyframes-job.json and the instruction
                                        for the Codex image tool (scripts/character/keyframes.sh)
    shots.py verify <video> [--only a,b]  every keyframe is a real 1080x1920 picture
    shots.py storyboard <video>         keyframes/storyboard.jpg, the sheet of gate A
    shots.py supplied <video> [segment] the plate of a C segment that shows a filmed phone
                                        (segments/<seg>/source/plate.mp4) and its insert.json
    shots.py reference <video> [segment]  the input clip of a motion-copy reaction (X): the
                                        reference post checked against its checksum, trimmed
                                        to the planned range, its burned-in text masked, read
                                        back by OCR (segments/<seg>/source/reference.mp4 and
                                        reference.json), and its first frame, the pose
                                        picture of the animate route's keyframe
                                        (source/first-frame.png)

A shot may continue from the clip before it ("continuity": {"from": "<nn>-<type>"}):
validate checks the pair and, once gate A is approved, refuses it while the previous clip has
no approved last frame (scripts/character/continuity.py); refs puts that frame (kind
neighbour-frame) in the keyframe's place.

A v2 plan (schema_version 2) is also checked by scripts/character/bridge.py: check runs
its plan checks, validate compares video.json with the plan's beats, words and overlays.

<video> is a folder under pipeline/character/. Paths inside a shot file: keyframes/... is
the video's folder; apps/... and pipeline/... are the workspace; anything else is the
handle's folder (apps/<slug>/handles/<handle>/). Exit 1 when a check fails.
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODELS = os.path.join(ROOT, "scripts", "character", "models.json")
STATE = os.path.join(ROOT, "pipeline", "character", "state.json")

# X: a silent reaction, the handle's own face with no voice and no lip sync.
GENERATED = ["T", "O", "G", "S", "H", "F", "B", "X"]
# R, P: the real recording; C: supplied media (a clip or a still); M: panels side by side
# or one inside another. None is generated.
NOT_GENERATED = ["R", "P", "C", "M"]
PHONE = ["O", "G", "S", "H", "F"]
APP_TYPES = PHONE + ["R", "P"]
INSERT_MODE = {"O": "over-shoulder", "G": "in-hand", "S": "show-to-camera", "H": "push", "F": "finger"}
# The only reference kinds a generation may carry (template/AGENTS.md, the character
# pipeline). Never an app UI, a screenshot or a screen recording.
GEN_KINDS = {"keyframe", "hero", "anchor", "subject", "set", "neighbour-frame", "voice", "motion_clip"}
# motion_clip: only on an X segment by motion copy (founder, 2026-10-04), and
# only the trimmed, masked copy that shots.py reference writes. Never the research file.
KEYFRAME_KINDS = {"hero", "anchor", "subject", "set", "keyframe", "pose_frame"}
# pose_frame: only on an X shot on the motion or animate route, and only the first frame of the
# masked clip (segments/<seg>/source/first-frame.png, shots.py reference): the pose, the
# framing and the room of the character's first frame, never the person.
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac")
VIDEO_EXT = (".mp4", ".mov")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")
KEYFRAME_SIZE = (1080, 1920)
# Who is in a keyframe, by the shot's framing_kind. "Exactly one person" holds only where
# a face is in the frame.
PEOPLE = {
    "face": "Exactly one person.",
    "hands_only": "Only one person's hands and forearms are in the picture: no face, no second person.",
    "subject_only": "No person in the picture, no hand, no body part: only the subjects named.",
}
MAX_WORDS_PER_S = 3.75          # 15 words per 4 s
STATUS_OK = {"video-setup", "live"}

PROBLEMS, NOTES = [], []
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bridge
import continuity
import demo


def bad(msg):
    PROBLEMS.append(msg)
    print(f"  ✗ {msg}")


def note(msg):
    NOTES.append(msg)
    print(f"  ! {msg}")


def good(msg):
    print(f"  ✓ {msg}")


def finish():
    print()
    if PROBLEMS:
        print(f"{len(PROBLEMS)} problem(s). Fix them before going on.")
        sys.exit(1)
    print("ok" + (f", {len(NOTES)} note(s)" if NOTES else ""))


def load(p):
    with open(p) as f:
        return json.load(f)


def placeholder(v):
    return v is None or (isinstance(v, str) and (not v.strip() or "<" in v))


def vdir(video):
    return os.path.join(ROOT, "pipeline", "character", video)


def plan_of(video):
    p = os.path.join(vdir(video), "plan.json")
    if not os.path.exists(p):
        sys.exit(f"no {os.path.relpath(p, ROOT)} -- production starts only from a locked, "
                 "approved plan; write it from docs/character/plan.example.json with the user")
    return load(p)


def handle_dir(plan):
    return os.path.join(ROOT, "apps", plan["app"], "handles", plan["handle"].lstrip("@"))


def resolve(video, plan, rel):
    """A path from a shot file, to an absolute path."""
    if rel.startswith("keyframes/") or rel.startswith("segments/"):
        return os.path.join(vdir(video), rel)
    if rel.startswith("apps/") or rel.startswith("pipeline/"):
        return os.path.join(ROOT, rel)
    return os.path.join(handle_dir(plan), rel)


def model_limits():
    spec = load(MODELS)
    slug = None
    if os.path.exists(STATE):
        slug = (load(STATE).get("model") or {}).get("slug")
    slug = slug or spec["default"]
    return slug, spec["known_model_limits"].get(slug, {})


def motion_route(shot):
    """The motion-copy route a shot names (models.json motion_copy.routes) and its
    model's limits, or (None, None, {}) when the route is unknown."""
    spec = load(MODELS)
    route = bridge.motion_route_name(bridge.motion_block(shot))
    rt = (bridge.motion_spec(spec).get("routes") or {}).get(route)
    return (route, rt, spec["known_model_limits"].get(rt["model"], {})) if rt else (None, None, {})


def pins(plan):
    out = []
    for c in plan.get("characters") or []:
        m = re.fullmatch(r"([a-z0-9][a-z0-9._-]*)@v(\d+)", str(c))
        out.append((c, m.group(1), int(m.group(2))) if m else (c, None, None))
    return out


def creator_for(plan, cid, ver):
    """The creator file of a pinned version: creator.json when it is that version, else
    the frozen versions/v<n>.json."""
    cdir = os.path.join(handle_dir(plan), "characters", cid)
    cur = os.path.join(cdir, "creator.json")
    if not os.path.exists(cur):
        return None, cur
    c = load(cur)
    if str(c.get("version")) == f"v{ver}":
        return c, cur
    frozen = os.path.join(cdir, "versions", f"v{ver}.json")
    return (load(frozen), frozen) if os.path.exists(frozen) else (None, frozen)


# ---------------------------------------------------------------------------- check
def cmd_check(video):
    plan = plan_of(video)
    print(f"plan  pipeline/character/{video}/plan.json")
    v2 = bridge.is_v2(plan)
    # A v2 plan may leave the set and outfit maps empty: entirely supplied or subject-only
    # media has no generated person to dress.
    for k in ("video_id", "app", "handle", "characters", "format", "app_insertion", "script",
              "beats", "approved") + (() if v2 else ("set", "outfit")):
        if k not in plan:
            bad(f"plan has no '{k}'")
    if PROBLEMS:
        finish()
    plan.setdefault("set", {})
    plan.setdefault("outfit", {})
    if plan["video_id"] != video:
        bad(f"plan video_id '{plan['video_id']}' is not the folder name '{video}'")
    ap = plan.get("approved") or {}
    if placeholder(ap.get("words")) or placeholder(ap.get("date")):
        bad("the plan is not approved: 'approved' needs the user's words and the date")
    else:
        good(f"approved {ap['date']}: \"{ap['words']}\"")
    fmt = plan.get("format") or {}
    if fmt.get("dimension") != "9:16":
        bad(f"format.dimension is {fmt.get('dimension')!r}; 9:16 is the only size for now")
    if not isinstance(fmt.get("length_s"), (int, float)):
        bad("format.length_s must be a number of seconds")
    ins = plan.get("app_insertion")
    if not isinstance(ins, bool):
        bad("app_insertion must be true or false")

    # The frozen script and the beats.
    ids = [l.get("id") for l in plan["script"]]
    if len(ids) != len(set(ids)):
        bad("two script lines share an id")
    char_ids = {cid for _, cid, _ in pins(plan) if cid}
    for l in plan["script"]:
        if placeholder(l.get("line")):
            bad(f"script line {l.get('id')} has no words")
        if l.get("speaker") not in char_ids | {"vo"}:
            bad(f"script line {l.get('id')}: speaker {l.get('speaker')!r} is not a pinned character or 'vo'")
    used = []
    for i, b in enumerate(plan["beats"], 1):
        for lid in b.get("lines") or []:
            if lid not in ids:
                bad(f"beat {i} names line {lid!r}, which the script does not have")
            used.append(lid)
        on = b.get("app_on_screen")
        if ins is False and (on not in (False, None) or b.get("screen_id")):
            bad(f"beat {i} shows the app, but app_insertion is false")
        if ins is True and on is True:
            sid = b.get("screen_id")
            if placeholder(sid):
                bad(f"beat {i} shows the app but names no screen_id")
            elif b.get("demo_source") == "motion_design":
                pass    # rebuilt from PRODUCT-SCREENS.md and rendered, not a library row (bridge.py checks it)
            else:
                screens = os.path.join(ROOT, "apps", plan["app"], "screens", "SCREENS.md")
                if not os.path.exists(screens):
                    bad(f"beat {i} needs screen {sid}, but apps/{plan['app']}/screens/SCREENS.md "
                        "does not exist -- the user provides the recordings first")
                elif sid not in open(screens).read():
                    bad(f"beat {i}: screen {sid} is not in SCREENS.md")
                if placeholder((plan.get("hero_strings") or {}).get(sid)):
                    note(f"beat {i}: no hero string for screen {sid}")
            if b.get("viewer_must") not in ("read", "recognise", "believe"):
                bad(f"beat {i}: viewer_must is read | recognise | believe")
    missing = [i for i in ids if i not in used]
    if missing:
        bad(f"script lines no beat carries: {', '.join(missing)}")
    if not PROBLEMS:
        good(f"{len(ids)} frozen line(s) in {len(plan['beats'])} beat(s); app_insertion "
             f"{'true' if ins else 'false'}")
    if v2:
        bridge.check_plan(plan, bridge.Out(bad, note, good), script_checked=True)

    # The pinned characters and the handle's world.
    hdir = handle_dir(plan)
    if not os.path.isdir(hdir):
        bad(f"no handle folder {os.path.relpath(hdir, ROOT)}")
        finish()
    world_p = os.path.join(hdir, "world.json")
    world = load(world_p) if os.path.exists(world_p) else {"fixed_subjects": [], "sets": []}
    if not os.path.exists(world_p):
        bad("the handle has no world.json -- run persona-identity (the video half)")
    sets = {s.get("id"): s for s in world.get("sets") or []}
    subjects = {s.get("id"): s for s in world.get("fixed_subjects") or []}
    beat_sets = {b.get("set_id") for b in plan["beats"] if not placeholder(b.get("set_id"))}
    # Motion copy makes its first frame from the reference clip's, room and clothes: a plan
    # whose generated beats are all motion-copy reactions names no set and no outfit. A
    # full-screen app beat (R or P) is never a video model's, so it does not count.
    gen_beats = [b for b in plan["beats"] if b.get("media_origin", "generated") == "generated"
                 and b.get("framing") != "app_screen"]
    # A written-route beat with a reference clip and no set_id also takes its first frame (room
    # and clothes) from the clip's own first frame, edited (the shot's keyframe_base).
    def clip_frame_beat(b):
        if bridge.motion_copy_ref(plan, b):
            return True
        rx = b.get("reaction") if isinstance(b.get("reaction"), dict) else {}
        return bool(bridge.reaction_refs(plan).get(rx.get("ref_id"))) and placeholder(b.get("set_id"))
    fr_only = v2 and bool(gen_beats) and all(clip_frame_beat(b) for b in gen_beats)
    for raw, cid, ver in pins(plan):
        if not cid:
            bad(f"character pin {raw!r} is not <character>@v<n>")
            continue
        c, cpath = creator_for(plan, cid, ver)
        if c is None:
            bad(f"{raw}: no creator file at {os.path.relpath(cpath, ROOT)} -- casting never runs "
                "per video; run persona-identity first (part A)")
            continue
        mascot = c.get("cast_kind") == "mascot"
        if mascot and placeholder((c.get("mascot") or {}).get("style_lock")):
            bad(f"{raw}: a mascot has its style_lock in creator.json (mascot.style_lock)")
        st = c.get("status")
        if st not in STATUS_OK:
            bad(f"{raw}: status {st!r}; P1 needs 'video-setup' or 'live' (persona-identity, mode 3)")
        elif st == "video-setup":
            note(f"{raw}: status video-setup -- the storyboard may be made (its keyframes count "
                 "toward the twenty-generation gate), but P2 waits for 'live'")
        else:
            good(f"{raw}: status live")
        hero = (c.get("anchors") or {}).get("hero") or "references/face.png"
        hero = hero.split(" ")[0]
        for label, rel in [("hero", hero)] + [(k, v) for k, v in (c.get("anchors") or {}).items()
                                               if k not in ("hero", "approved") and isinstance(v, str)]:
            if placeholder(rel):
                continue
            if not os.path.exists(os.path.join(hdir, rel)):
                (bad if label == "hero" else note)(f"{raw}: anchor {label} missing ({rel})")
        if not (c.get("anchors") or {}).get("approved"):
            bad(f"{raw}: no approved anchors in creator.json -- the video half is not done")
        vr = ((c.get("voice_profile") or {}).get("voice_reference") or {})
        if mascot:
            pass                      # a mascot speaks with its narrator voice (narrators[])
        elif placeholder(vr.get("approved")):
            note(f"{raw}: no approved voice reference -- talking segments cannot be generated "
                 "until character-voice is done")
        s = (plan.get("set") or {}).get(cid)
        if placeholder(s) and fr_only:
            good(f"{raw}: no set; motion copy takes the room from the reference clip's first frame")
        elif placeholder(s) and v2 and beat_sets:
            good(f"{raw}: the sets come from the beats ({', '.join(sorted(beat_sets))})")
        elif placeholder(s):
            bad(f"{raw}: the plan names no set")
        elif s not in sets:
            bad(f"{raw}: set {s!r} is not in world.json")
        else:
            if s not in (c.get("sets") or []):
                note(f"{raw}: set {s!r} is not in the character's own sets list")
            plate = sets[s].get("plate")
            if not plate or not os.path.exists(os.path.join(hdir, plate)):
                bad(f"{raw}: set {s!r} has no plate picture ({plate})")
            else:
                good(f"{raw}: set {s} ({plate})")
        o = (plan.get("outfit") or {}).get(cid)
        outfits = {x.get("id"): x for x in c.get("outfits") or []}
        if placeholder(o) and mascot:
            pass                      # a mascot's look is its style lock
        elif placeholder(o) and fr_only:
            good(f"{raw}: no outfit; motion copy takes the clothes from the reference clip's first frame")
        elif placeholder(o):
            bad(f"{raw}: the plan names no outfit")
        elif o not in outfits:
            bad(f"{raw}: outfit {o!r} is not in creator.json outfits")
        elif not os.path.exists(os.path.join(hdir, outfits[o].get("reference", ""))):
            bad(f"{raw}: outfit {o!r} has no anchor picture ({outfits[o].get('reference')})")
        else:
            good(f"{raw}: outfit {o}")
        for fs in c.get("fixed_subjects") or []:
            if placeholder(fs):
                continue
            if fs not in subjects:
                bad(f"{raw}: fixed subject {fs!r} is not in world.json")
            elif subjects[fs].get("origin") == "real":
                pass                  # a real animal: supplied footage only, no picture to generate from
            elif not os.path.exists(os.path.join(hdir, subjects[fs].get("reference", ""))):
                bad(f"{raw}: fixed subject {fs!r} has no picture")
    if v2:
        # The world of the generated beats: each set has its plate, each generated subject
        # its picture. A real subject is never generated, so it needs none.
        for b in plan["beats"]:
            if b.get("source_asset_ids") or b.get("layout", "sequence") != "sequence":
                continue
            sid = b.get("set_id")
            if not placeholder(sid) and sid in sets:
                plate = sets[sid].get("plate")
                if not plate or not os.path.exists(os.path.join(hdir, plate)):
                    bad(f"beat {b.get('id')}: set {sid!r} has no plate picture ({plate})")
            for fs in b.get("subject_ids") or []:
                x = subjects.get(fs) or {}
                if x and x.get("origin") != "real" and \
                        not os.path.exists(os.path.join(hdir, x.get("reference") or "-")):
                    bad(f"beat {b.get('id')}: fixed subject {fs!r} has no picture")
    slug, lim = model_limits()
    good(f"model {slug}: {lim.get('min_duration_s')} to {lim.get('max_duration_s')} s, "
         f"at most {lim.get('max_reference_images')} reference pictures")
    if not PROBLEMS:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "character", "state.py"),
                            "init", video, "--app-insertion", "yes" if ins else "no"],
                           capture_output=True, text=True)
        print("  " + (r.stdout.strip() or r.stderr.strip()))
    finish()


# ---------------------------------------------------------------------------- validate
def shot_files(video):
    d = os.path.join(vdir(video), "shots")
    if not os.path.isdir(d):
        return {}
    return {f[:-5]: load(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".json")}


def seg_name(n, t):
    return f"{int(n):02d}-{t.lower()}"


def kinded(refs):
    """The references with the kind names of 2026-10-19 (bridge.OLD_KIND: a shot written
    before then says face_replace_clip and face_replace_frame)."""
    return [dict(r, kind=bridge.ref_kind(r.get("kind"))) if isinstance(r, dict) else r for r in refs or []]


def gen_refs(shot):
    return kinded((shot.get("video") or {}).get("references"))


def kf_refs(shot):
    return kinded(shot.get("keyframe_references"))


def edit_base(video, plan, shot):
    """The picture an edit still starts from, absolute, else None. The shot's keyframe_base;
    by default (2026-10-30) the pose picture of an X shot on the motion or animate
    route, so the first frame keeps the clip's head turn, gaze, hands, crop and camera.
    keyframe_base false makes a new picture from the references instead."""
    b = shot.get("keyframe_base")
    if b is False:
        return None
    if isinstance(b, str) and b:
        return resolve(video, plan, b)
    fx = shot.get("motion_copy", shot.get("face_replace"))
    if str(shot.get("segment_type", "")).upper() != "X" or not isinstance(fx, dict) \
            or fx.get("route", "motion") not in ("motion", "animate"):
        return None
    pose = [r["file"] for r in kf_refs(shot) if r.get("kind") == "pose_frame"]
    return resolve(video, plan, pose[0]) if pose else None


def supplied_paths(plan):
    """Every supplied file of the plan, absolute. Supplied footage is output media, never
    the conditioning of a generation."""
    return {os.path.realpath(os.path.join(ROOT, a["path"])) for a in plan.get("assets") or []
            if isinstance(a.get("path"), str)}


def reaction_marks(plan):
    """What names a reference reaction on disk: its post id, post folder and video path.
    The reference drives the written performance only; its clip is never a reference of a
    generation."""
    marks = set()
    for r in plan.get("reaction_refs") or []:
        for k in ("post_id", "post_dir", "video_path"):
            if isinstance(r.get(k), str) and r[k].strip():
                marks.add(r[k].strip().rstrip("/"))
    return marks


def check_refs(video, plan, name, refs, kinds, max_images, what, fr_clip=None, fr_frame=None):
    """fr_clip: the one motion-copy input this shot may carry (an X segment by
    motion copy), else None and no clip is allowed. fr_frame: the one pose picture a
    keyframe of the animate route may carry, else None and none is allowed."""
    images = 0
    supplied = supplied_paths(plan)
    posts = reaction_marks(plan)
    for r in refs:
        f, k = r.get("file"), r.get("kind")
        if placeholder(f):
            bad(f"{name}: a {what} reference has no file")
            continue
        if k not in kinds:
            bad(f"{name}: {what} reference {f} has kind {k!r}; allowed: {', '.join(sorted(kinds))}")
        if "/screens/" in f:
            bad(f"{name}: {f} is from the screen library -- the app is never a reference")
        if "/supplied/" in f or os.path.realpath(resolve(video, plan, f)) in supplied:
            bad(f"{name}: {f} is supplied media -- it goes into the video as it is, never into a generation")
        if f.startswith("research/") or "/research/" in f or any(pid in f for pid in posts):
            bad(f"{name}: {f} is research footage or the reference reaction -- never attached as it is; "
                "a motion-copy reaction uses the trimmed, masked copy (shots.py reference)")
        if k == "pose_frame":
            if not fr_frame:
                bad(f"{name}: {f} is a motion-copy pose picture; only the keyframe of an X shot on the animate "
                    "route carries one")
            elif f != fr_frame:
                bad(f"{name}: the pose picture is {fr_frame}, not {f}")
        if k == "motion_clip":
            if not fr_clip:
                bad(f"{name}: {f} is a motion-copy clip; only an X segment by motion copy carries one")
            elif f != fr_clip:
                bad(f"{name}: the motion-copy clip is {fr_clip}, not {f}")
            if not f.lower().endswith(VIDEO_EXT):
                bad(f"{name}: {f}: a motion-copy clip is a video")
        elif f.lower().endswith(AUDIO_EXT):
            if k != "voice":
                bad(f"{name}: {f} is audio but its kind is {k!r}")
        elif f.lower().endswith(IMAGE_EXT):
            images += 1
            if k == "voice":
                bad(f"{name}: {f} is a picture but its kind is 'voice'")
        else:
            bad(f"{name}: {f} is neither a picture nor an audio clip")
        if k in ("motion_clip", "pose_frame") and not os.path.exists(os.path.join(vdir(video), f)):
            bad(f"{name}: {f} is not written yet (shots.py reference {video} {name})")
            continue
        if k not in ("motion_clip", "pose_frame") and not os.path.exists(resolve(video, plan, f)) \
                and not f.startswith("keyframes/"):
            bad(f"{name}: {what} reference missing on disk: {f}")
    if max_images and images > max_images:
        bad(f"{name}: {images} {what} reference pictures; the model takes at most {max_images} "
            "(order: keyframe, hero, each fixed subject in the shot, then one angle or the "
            "neighbour frame)")
    return images


def cmd_validate(video):
    plan = plan_of(video)
    vp = os.path.join(vdir(video), "video.json")
    if not os.path.exists(vp):
        sys.exit(f"no pipeline/character/{video}/video.json -- write it from "
                 "docs/character/video.example.json")
    v = load(vp)
    shots = shot_files(video)
    slug, lim = model_limits()
    lo, hi = lim.get("min_duration_s") or 1, lim.get("max_duration_s") or 999
    ins = plan.get("app_insertion") is True
    lines = {l["id"]: l for l in plan["script"]}
    order = [l["id"] for l in plan["script"]]
    print(f"video.json  {len(v.get('segments') or [])} segment(s); model {slug} ({lo} to {hi} s)")
    if v.get("app_insertion") is not plan.get("app_insertion"):
        bad("video.json app_insertion differs from the plan")
    if v.get("characters") != plan.get("characters"):
        bad("video.json characters differ from the plan's pins")
    seen, last, total = [], -1, 0.0
    for seg in v.get("segments") or []:
        t = str(seg.get("type", "")).upper()
        n = seg.get("n")
        name = seg_name(n, t) if t else f"segment {n}"
        if t not in GENERATED + NOT_GENERATED:
            bad(f"{name}: type {t!r} is not one of {', '.join(GENERATED + NOT_GENERATED)}")
            continue
        if not ins and (t in APP_TYPES or seg.get("insert")
                        or any(p.get("screen_id") for p in seg.get("panels") or [])):
            bad(f"{name}: a {t} segment shows the app, but the plan has no app insertion")
        sl = seg.get("script_lines") or []
        if isinstance(sl, str):
            sl = [x.strip() for x in sl.split(",") if x.strip()]
        for lid in sl:
            if lid == "demo-vo":
                continue
            if lid not in lines:
                bad(f"{name}: line {lid!r} is not in the plan")
                continue
            idx = order.index(lid)
            if idx < last and not seg.get("shared"):
                bad(f"{name}: line {lid} comes before a line of an earlier segment")
            last = max(last, idx)
            seen.append(lid)
        if t in ("R", "P"):
            if placeholder(seg.get("screen_id")):
                bad(f"{name}: an {t} segment needs a screen_id")
            if demo.segment_story(plan, seg.get("beat_ids") or []):
                note(f"{name}: {t} by motion design: rendered locally (motion_design.py start, render, check), "
                     "approved at gate B (review.py motion), never generated")
            else:
                note(f"{name}: {t} is not generated; its length comes from the recording")
            continue
        if t == "C":
            if placeholder(seg.get("asset_id")):
                bad(f"{name}: a C segment names the supplied asset it shows (asset_id)")
            if seg.get("insert") and placeholder((seg.get("insert") or {}).get("screen_id")):
                bad(f"{name}: a filmed phone's insert names its screen_id")
        if t == "M":
            ps = seg.get("panels") or []
            if len(ps) < 2:
                bad(f"{name}: an M segment has two panels or more")
            for p in ps:
                srcs = [k for k in ("asset_id", "project", "screen_id") if not placeholder(p.get(k))]
                if len(srcs) != 1:
                    bad(f"{name}: panel {p.get('id')} names one source: asset_id, project (an approved "
                        "B segment) or screen_id")
        if t in PHONE + ["C", "M"] and demo.segment_story(plan, seg.get("beat_ids") or []):
            note(f"{name}: its screen by motion design (the user's choice): motion_design.py start, render, check, "
                 "review.py motion, then " + ("the panel takes the render at assembly" if t == "M" else
                                              "motion_design.py fill and composite.sh, as for a recording"))
        if t in ("C", "M"):
            continue
        shot = shots.get(name)
        if shot is None:
            bad(f"{name}: no shots/{name}.json")
            continue
        if str(shot.get("segment_type", "")).upper() != t:
            bad(f"{name}: the shot file says type {shot.get('segment_type')!r}")
        sv = shot.get("video") or {}
        dur, trim = sv.get("duration_seconds"), sv.get("trim_to_seconds")
        fr = None
        if t == "X":
            bmap = {b.get("id"): b for b in plan.get("beats") or []}
            rb = [bmap[b] for b in seg.get("beat_ids") or [] if b in bmap and "reaction" in bmap[b]]
            fr = bridge.motion_copy_ref(plan, rb[0]) if rb else None
        fr_clip = bridge.motion_block(shot).get("clip") if fr else None
        fr_frame = None
        fr_lim = None
        if fr:
            # The segment is as long as the clip. The exact routes keep the clip's timing and
            # length; the guided route generates its template's length and is trimmed to it.
            want = fr["end_s"] - fr["start_s"]
            if not isinstance(trim, (int, float)) or abs(trim - want) > 0.05:
                bad(f"{name}: trim_to_seconds {trim!r}; a motion-copy reaction is its clip's {want:g} s")
            total += want
            route, rt, fr_lim = motion_route(shot)
            if rt and rt.get("first_frame") == "keyframe":
                fr_frame = f"segments/{name}/source/first-frame.png"
            if rt and rt["length"] == "exact" and dur is not None:
                bad(f"{name}: duration_seconds {dur!r}; the {route} route has no length of its own (null)")
            elif rt and rt["length"] != "exact" and (dur != rt.get("duration_s") or dur < want):
                bad(f"{name}: duration_seconds {dur!r}; the {route} route generates {rt.get('duration_s')} s "
                    f"(its template version), at least the clip's {want:g} s, and is trimmed to it")
            sv_ = fr_lim.get("source_video") or {}
            if rt and not sv_.get("min_s", 0) <= want <= sv_.get("max_s", 1e9):
                bad(f"{name}: the clip is {want:g} s; {rt['model']} takes a video of {sv_.get('min_s')} to "
                    f"{sv_.get('max_s')} s -- a shorter range, or the other route")
            check_reference(video, plan, name, shot, fr)
        elif not isinstance(dur, int) or not lo <= dur <= hi:
            bad(f"{name}: duration_seconds {dur!r}; the model takes whole seconds from {lo} to {hi}")
            dur = lo
        # Under the generated length is a hard rule; the 3 s floor is guidance (2026-10-21), noted.
        if not fr and trim not in (None, "null") and not (isinstance(trim, (int, float)) and 0 < trim < dur):
            bad(f"{name}: trim_to_seconds {trim!r}; it is the planned length, under the generated length, or null")
            trim = None
        elif not fr and isinstance(trim, (int, float)) and trim < 3:
            note(f"{name}: trim_to_seconds {trim:g}, under 3 s: a very short cut (the user's choice)")
        planned = trim if isinstance(trim, (int, float)) else dur
        if not fr:
            total += planned
        words = sum(len(lines[l]["line"].split()) for l in sl if l in lines)
        if words and words / planned > MAX_WORDS_PER_S:
            note(f"{name}: {words} words in {planned} s is over {MAX_WORDS_PER_S} words a second: it may sound "
                 "rushed and the lip sync may drift (the user's choice)")
        if t in ("H", "F") and sl:
            bad(f"{name}: an {t} segment speaks no line on camera; its audio is laid at assembly")
        if t == "X":
            if sl or seg.get("audio_from"):
                bad(f"{name}: an X segment is a silent reaction: no line, no audio_from (a reaction hook is "
                    "never spoken)")
            # A motion copy takes the clip's framing; a visible face is not needed (founder, 2026-10-19).
            if shot.get("framing_kind") != "face" and not fr:
                bad(f"{name}: a written X segment shows the face (framing_kind face)")
            if any(r.get("kind") == "voice" for r in gen_refs(shot)):
                bad(f"{name}: an X segment is silent: no voice reference")
            if not isinstance(shot.get("reaction"), dict):
                bad(f"{name}: an X shot carries its beat's reaction (the reference and the written performance)")
        if t == "B" and sl and not seg.get("audio_from"):
            bad(f"{name}: a B segment is silent; its lines are a narration laid at assembly (audio_from)")
        if t == "B":
            fk = shot.get("framing_kind")
            if fk not in PEOPLE:
                bad(f"{name}: framing_kind is face, hands_only or subject_only")
            elif fk == "face" and shot.get("cast_kind") != "mascot":
                bad(f"{name}: a B segment with a face is an approved mascot; a human face that acts "
                    "silently is still a T segment's character")
            if any(r.get("kind") == "voice" for r in gen_refs(shot)):
                bad(f"{name}: a B segment is silent: no voice reference")
        for side in ("left", "right"):
            if placeholder((shot.get("hands") or {}).get(side)):
                bad(f"{name}: hands.{side} has no job")
        phone = shot.get("phone") or {}
        if t in PHONE:
            if not phone.get("present") or phone.get("screen") != "green":
                bad(f"{name}: a {t} segment has the phone up and green from the first frame")
            if placeholder(phone.get("screen_id")):
                bad(f"{name}: phone.screen_id names the screen from SCREENS.md")
        elif phone.get("present"):
            bad(f"{name}: a {t} segment has no phone (the app is shown only by O, G, S, H, F, R or P)")
        if t == "H" and placeholder(((shot.get("phone_motion") or {}).get("push") or {}).get("end_still")):
            bad(f"{name}: an H segment needs its end still (phone_motion.push.end_still)")
        # The guided route has no keyframe (the clip leads); every other generated shot has one.
        if placeholder(shot.get("keyframe_prompt")) and not (fr and not fr_frame):
            bad(f"{name}: no keyframe_prompt")
        check_refs(video, plan, name, kf_refs(shot), KEYFRAME_KINDS, None, "keyframe",
                   fr_frame=fr_frame)
        check_refs(video, plan, name, gen_refs(shot), GEN_KINDS,
                   (fr_lim if fr_lim else lim).get("max_reference_images"), "generation", fr_clip)
        if t == "T" and not any(r.get("kind") == "voice" for r in gen_refs(shot)) and sl:
            bad(f"{name}: a talking segment carries the voice reference")
        if fr:
            kinds = [r.get("kind") for r in gen_refs(shot)]
            if kinds.count("motion_clip") != 1:
                bad(f"{name}: a motion-copy reaction carries its clip once (kind motion_clip)")
            if fr_frame:
                # motion, animate: the approved keyframe is the subject; the clip gives the motion only.
                kk = [r.get("kind") for r in kf_refs(shot)]
                if kinds != ["motion_clip", "keyframe"] or \
                        [r.get("file") for r in gen_refs(shot) if r.get("kind") == "keyframe"] != [f"keyframes/{name}.png"]:
                    bad(f"{name}: the {route} route carries the clip (motion_clip) and the shot's own "
                        f"keyframe (keyframes/{name}.png), in that order, nothing else")
                if "hero" not in kk or kk.count("pose_frame") != 1:
                    bad(f"{name}: the {route} keyframe is made from the character's hero (kind hero) and the clip's "
                        f"first frame ({fr_frame}, kind pose_frame)")
            elif rt and rt.get("clip") == "original":
                # replace: the original clip and one picture of the character's face, nothing else.
                if len(kinds) != 2 or kinds[0] != "motion_clip" or kinds[1] not in ("hero", "anchor"):
                    bad(f"{name}: the {route} route carries the clip (motion_clip), then one picture of the "
                        "character's face (kind hero or anchor), nothing else")
            elif "hero" not in kinds:
                bad(f"{name}: a motion-copy reaction carries the character's approved face (kind hero), the "
                    "identity the model puts in")
        elif not any(r.get("kind") == "keyframe" for r in gen_refs(shot)):
            bad(f"{name}: every generated segment starts from its own keyframe (a 'keyframe' reference)")
    # Continuity: a shot that continues from the clip before it, and that clip's last frame.
    for level, msg in continuity.rules(video, v, shots, slug, lim):
        (bad if level == "bad" else note)(msg)
    ap = os.path.join(vdir(video), "approval.json")
    gate_a = os.path.exists(ap) and (load(ap).get("gate_a_storyboard") or {}).get("decision") == "approve"
    for prev, name in continuity.continuing(video):
        ok, why, info = continuity.state(video, name)
        if ok:
            good(f"{name} continues from {prev}: {info['file']} (sha256 {info['sha256'][:12]})")
        elif gate_a:
            bad(f"{name} continues from {prev}: {why}")
        else:
            note(f"{name} continues from {prev}: its first frame is {prev}'s last, taken when {prev} is approved "
                 "at gate B (the storyboard shows its keyframe)")
    missing = [l for l in order if l not in seen]
    if missing:
        bad(f"lines no segment carries: {', '.join(missing)}")
    target = (plan.get("format") or {}).get("length_s")
    if bridge.is_v2(plan):
        print(f"bridge: video.json against plan revision {plan.get('revision')}")
        bridge.check_video(plan, v, shots, bridge.Out(bad, note, good))
    elif isinstance(target, (int, float)) and total and abs(total - target) > 0.25 * target:
        note(f"the generated segments plan {total:g} s against a target of {target} s "
             "(R and P segments add their recordings' length)")
    finish()


# ---------------------------------------------------------------------------- refs
def cmd_refs(video, only):
    plan = plan_of(video)
    _, lim = model_limits()
    shots = shot_files(video)
    if not shots:
        sys.exit("no shot files -- write shots/<nn>-<type>.json first")
    for name, shot in shots.items():
        if only and name not in only:
            continue
        refs = gen_refs(shot)
        fr_lim = motion_route(shot)[2] if name.endswith("-x") and bridge.motion_block(shot) else None
        n = check_refs(video, plan, name, refs, GEN_KINDS, (fr_lim or lim).get("max_reference_images"),
                       "generation", bridge.motion_block(shot).get("clip") if name.endswith("-x") else None)
        sdir = os.path.join(vdir(video), "segments", name)
        os.makedirs(sdir, exist_ok=True)
        rows = [{"kind": r["kind"], "file": os.path.relpath(resolve(video, plan, r["file"]), ROOT),
                 "binding": r.get("role", "")} for r in refs]
        prev = continuity.source_of(shot)
        if prev:
            # A continuing clip opens on the last frame of the clip before it: that frame takes
            # the keyframe's place, first. It is written when the previous clip is approved.
            fr = {"kind": "neighbour-frame", "file": continuity.frame_rel(video, prev),
                  "binding": f"the first frame: the last frame of {prev}, the clip this one continues",
                  "continuity": {"from": prev}}
            rows = [fr] + [r for r in rows if r["kind"] != "keyframe"]
        route = "reference" if name.endswith("-x") else bridge.gen_route(shot)
        rp = os.path.join(sdir, "refs.json")
        if route == "text":
            # Text-to-video takes no picture: the prompt alone (models.json routes.text).
            if os.path.exists(rp):
                os.remove(rp)
            msg = f"{name}: no refs.json (the text route: the prompt alone, no reference picture)"
        else:
            if route == "image":
                # Image-to-video takes one picture, the first frame: the previous clip's last
                # frame when it continues, else the shot's keyframe (approved at gate A).
                kf = [r for r in rows if r["kind"] == "keyframe"] or [{
                    "kind": "keyframe", "file": os.path.relpath(os.path.join(vdir(video), "keyframes", f"{name}.png"), ROOT),
                    "binding": "the first frame"}]
                rows = [fr] if prev else kf[:1]
            out = {"_comment": "Written by scripts/character/shots.py refs from the shot file. "
                               "generate.sh accepts only these kinds.",
                   "references": rows}
            json.dump(out, open(rp, "w"), indent=2)
            nv = sum(1 for r in refs if r.get("kind") == "motion_clip")
            msg = (f"{name}: refs.json, the first frame only (the image route)" if route == "image" else
                   f"{name}: refs.json, {n} picture(s), {len(refs) - n - nv} audio" + (f", {nv} video" if nv else ""))
        if prev:
            msg += f"; opens on the last frame of {prev}" + ("" if os.path.exists(os.path.join(ROOT, fr["file"]))
                                                            else " (taken when it is approved)")
        t = str(shot.get("segment_type", "")).upper()
        if t in PHONE:
            ip = os.path.join(sdir, "insert.json")
            if not os.path.exists(ip):
                sid = (shot.get("phone") or {}).get("screen_id")
                dur = (shot.get("video") or {}).get("duration_seconds") or 5
                json.dump({
                    "_comment": "Written by P1 from the plan. P4 (character-composite) fills the "
                                "source, the beats and the tracking; see docs/character/insert.example.json.",
                    "mode": INSERT_MODE[t], "screen_id": sid, "source": None,
                    "plate_window": [0.0, float(dur)],
                    "hero": {"text": (plan.get("hero_strings") or {}).get(sid)},
                }, open(ip, "w"), indent=2)
                msg += "; insert.json started"
        print(f"  {msg}")
    finish()


# ---------------------------------------------------------------------------- keyframes
def kf_targets(shot, name):
    out = [(name, shot.get("keyframe_prompt"), f"keyframes/{name}.png")]
    push = ((shot.get("phone_motion") or {}).get("push") or {})
    if str(shot.get("segment_type", "")).upper() == "H" and shot.get("keyframe_end_prompt"):
        out.append((f"{name}-end", shot["keyframe_end_prompt"], push.get("end_still") or f"keyframes/{name}-end.png"))
    return out


def cmd_job(video, only):
    plan = plan_of(video)
    shots = shot_files(video)
    if not shots:
        sys.exit("no shot files -- write shots/<nn>-<type>.json first")
    kdir = os.path.join(vdir(video), "keyframes")
    os.makedirs(kdir, exist_ok=True)
    stills, attach = [], []
    for name, shot in shots.items():
        if only and name not in only:
            continue
        refs = []
        for r in kf_refs(shot):
            p = resolve(video, plan, r["file"])
            if not os.path.exists(p):
                bad(f"{name}: keyframe reference missing: {r['file']}")
                continue
            refs.append({"kind": r.get("kind"), "file": p})
            if p not in attach:
                attach.append(p)
        # An edit still (2026-10-30): the reaction's first frame is the clip's own first
        # frame, edited. The tool replaces the person, the room and the caption and keeps the
        # head turn, the gaze, the hands, the crop, the camera and the light as they are.
        base = edit_base(video, plan, shot)
        if base and not os.path.exists(base):
            bad(f"{name}: keyframe_base missing: {shot.get('keyframe_base')}")
            continue
        for key, prompt, rel in kf_targets(shot, name):
            if placeholder(prompt):
                bad(f"{key}: no prompt")
                continue
            still = {"name": key, "prompt": prompt, "references": refs,
                     "people": PEOPLE.get(shot.get("framing_kind") or "face", PEOPLE["face"]),
                     "out": resolve(video, plan, rel)}
            if base and key == name:
                still["base"] = base
                still["references"] = [r for r in refs if r["file"] != base]
                if base in attach:
                    attach.remove(base)
                attach.insert(0, base)
            stills.append(still)
    if PROBLEMS:
        finish()
    job = {"video": video, "size": list(KEYFRAME_SIZE), "stills": stills, "attach": attach}
    jp = os.path.join(kdir, "keyframes-job.json")
    json.dump(job, open(jp, "w"), indent=2)
    w, h = KEYFRAME_SIZE
    instr = f"""Read the job file {jp}. It lists the keyframes of one character video: for each
still, a prompt and the reference images it uses. The references are attached. Make the
pictures with your built-in image generation tool, one call per still (never one call for
several, never code that calls an image API).

For each still in the job's "stills":
  1. Use its "prompt" as written. Its "references" are the person (or the mascot), the
     outfit, the room and any fixed subject: the picture must show the same person (same
     face, hair and signature details), in that outfit, in that room, with each fixed
     subject in its true size and exact count. A reference of kind "pose_frame"
     is a pose picture: take only its pose, framing, camera angle, light and room from
     it, never its person's face, hair or identity, and never a band, a blur or text. Who is in the picture is the still's
     "people" rule, as written. No text, no captions, no logo in the picture. A phone
     screen, when there is one, is flat solid green (RGB 0 177 64).
     A still with a "base" is an edit, not a new picture: give the tool the "base" file as
     the picture to edit, with the other references beside it, and change only what the
     prompt names. Everything else stays exactly as in the base: the head turn, where the
     eyes look, the expression, the hands, the crop, the camera angle and the light.
  2. Ask the tool for a portrait picture (1024x1536).
  3. Save the generated file next to the still's "out" path as <out without .png>-raw.png,
     then make "out" at exactly {w}x{h} with ffmpeg:
       ffmpeg -y -loglevel error -i <raw>.png -vf "scale={w}x{h}:force_original_aspect_ratio=increase,crop={w}:{h}" <out>
  4. Go to the next still. Do not stop on a failed still: note its name and continue.
When every still is done, write {kdir}/keyframes-result.md: one line per still, "<name>:
<out> {w}x{h}" or "<name>: FAILED <why>", then one line "done". Your last message is the
contents of that file and nothing else. Do not run any verify step; the caller does.
"""
    open(os.path.join(kdir, "keyframes-instruction.txt"), "w").write(instr)
    print(f"job: {len(stills)} still(s), {len(attach)} reference file(s) -> {os.path.relpath(jp, ROOT)}")
    finish()


def size_of(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "csv=p=0", p], capture_output=True, text=True)
    try:
        a, b = r.stdout.strip().split(",")[:2]
        return int(a), int(b)
    except Exception:
        return None


def cmd_verify(video, only):
    plan = plan_of(video)
    for name, shot in shot_files(video).items():
        if only and name not in only:
            continue
        for key, _, rel in kf_targets(shot, name):
            p = resolve(video, plan, rel)
            if not os.path.exists(p) or os.path.getsize(p) == 0:
                bad(f"{key}: no keyframe at {rel}")
                continue
            sz = size_of(p)
            if sz != KEYFRAME_SIZE:
                bad(f"{key}: {rel} is {sz}, wanted {KEYFRAME_SIZE[0]}x{KEYFRAME_SIZE[1]}")
            else:
                good(f"{key}: {rel}")
    finish()


def cmd_supplied(video, only):
    """A C segment that shows a filmed phone gets a plate, like a generated phone segment:
    the approved range of the supplied clip, checked against its checksum, at
    segments/<nn>-c/source/plate.mp4, and a first insert.json. The plate then goes
    through the same gates (qc.py, review.py segment, composite.sh): nothing is relaxed."""
    plan = plan_of(video)
    vp = os.path.join(vdir(video), "video.json")
    if not os.path.exists(vp):
        sys.exit("no video.json")
    assets = {a.get("id"): a for a in plan.get("assets") or []}
    n = 0
    for seg in load(vp).get("segments") or []:
        name = seg_name(seg.get("n"), str(seg.get("type", "")))
        if str(seg.get("type", "")).upper() != "C" or not seg.get("insert") or (only and name not in only):
            continue
        a = assets.get(seg.get("asset_id"))
        if not a or a.get("kind") != "clip":
            bad(f"{name}: a filmed phone is a supplied clip (asset {seg.get('asset_id')!r})")
            continue
        src = os.path.join(ROOT, a["path"])
        if not os.path.exists(src) or bridge.sha256_file(src) != a.get("sha256"):
            bad(f"{name}: {a['path']} is missing or does not match its sha256")
            continue
        rng = seg.get("source_range_s") or a.get("trim_s")
        sdir = os.path.join(vdir(video), "segments", name)
        os.makedirs(os.path.join(sdir, "source"), exist_ok=True)
        plate = os.path.join(sdir, "source", "plate.mp4")
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{rng[0]:.3f}", "-to", f"{rng[1]:.3f}",
                            "-i", src, "-c:v", "libx264", "-crf", "12", "-preset", "medium",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", plate],
                           capture_output=True, text=True)
        if r.returncode != 0:
            bad(f"{name}: ffmpeg could not cut the plate: {r.stderr[-300:]}")
            continue
        ins = seg["insert"]
        ip = os.path.join(sdir, "insert.json")
        if not os.path.exists(ip):
            json.dump({"_comment": "Written by shots.py supplied for a filmed phone in a supplied clip. "
                                   "P4 fills the source, the beats and the tracking; the gates are those "
                                   "of the mode (docs/character/insert.example.json).",
                       "mode": ins.get("mode") or "in-hand", "screen_id": ins.get("screen_id"),
                       "source": None, "plate_window": [0.0, round(rng[1] - rng[0], 3)],
                       "hero": {"text": (plan.get("hero_strings") or {}).get(ins.get("screen_id"))}},
                      open(ip, "w"), indent=2)
        good(f"{name}: plate {os.path.relpath(plate, ROOT)} ({rng[0]:g} to {rng[1]:g} s of {a['id']})")
        n += 1
    if not n and not PROBLEMS:
        note("no C segment with a filmed phone (segments[].insert) in video.json")
    finish()


def mask_filter(masks, w, h):
    """The ffmpeg filter that hides burned-in text: crop bands at an edge (then scale back
    to the full frame), blur or box the rest. Rects are shares of the frame."""
    parts, last, n = [], "[0:v]", 0
    for m in masks:
        x, y, mw, mh = m["rect"]
        px, py, pw, ph = int(x * w), int(y * h), max(2, int(mw * w)), max(2, int(mh * h))
        if m["how"] == "box":
            parts.append(f"{last}drawbox=x={px}:y={py}:w={pw}:h={ph}:color=black@1:t=fill[m{n}]")
        elif m["how"] == "blur":
            parts.append(f"{last}split[b{n}][c{n}];[c{n}]crop={pw}:{ph}:{px}:{py},boxblur=luma_radius=min(h\\,w)/2:"
                         f"luma_power=4:chroma_radius=min(cw\\,ch)/2:chroma_power=4[k{n}];"
                         f"[b{n}][k{n}]overlay={px}:{py}[m{n}]")
        else:
            continue
        last, n = f"[m{n}]", n + 1
    # Crops: keep the largest rectangle with no crop band, then fill the frame again.
    kx0, ky0, kx1, ky1 = 0.0, 0.0, 1.0, 1.0
    for m in masks:
        if m["how"] != "crop":
            continue
        x, y, mw, mh = m["rect"]
        if y <= 0.001 and mh < 0.5:
            ky0 = max(ky0, y + mh)
        elif y + mh >= 0.999 and mh < 0.5:
            ky1 = min(ky1, y)
        elif x <= 0.001:
            kx0 = max(kx0, x + mw)
        else:
            kx1 = min(kx1, x)
    if (kx0, ky0, kx1, ky1) != (0.0, 0.0, 1.0, 1.0):
        cw, ch = int((kx1 - kx0) * w) // 2 * 2, int((ky1 - ky0) * h) // 2 * 2
        parts.append(f"{last}crop={cw}:{ch}:{int(kx0 * w)}:{int(ky0 * h)},"
                     f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}[m{n}]")
        last = f"[m{n}]"
    return ";".join(parts), last


def read_text(video_file, work, n=6):
    """The text OCR reads on n frames of a clip: {t: text}, or None with no OCR engine."""
    import ocr
    d = bridge.probe(video_file)[0] or 0
    frames = []
    for i in range(n):
        t = d * (i + 0.5) / n
        f = os.path.join(work, f"ocr-{i}.png")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video_file, "-frames:v", "1", f],
                       capture_output=True)
        frames.append((round(t, 2), f))
    got = ocr.read([f for _, f in frames])
    if got is None:
        return None
    return {t: re.sub(r"\s+", " ", got.get(f, "")).strip() for t, f in frames}


def check_reference(video, plan, name, shot, r):
    """validate: the motion-copy input of an X shot exists, is the planned range of the
    pinned clip, masked as the shot says, and OCR reads no text on it."""
    rp = os.path.join(vdir(video), "segments", name, "source", "reference.json")
    if not os.path.exists(rp):
        bad(f"{name}: no source/reference.json -- run shots.py reference {video} {name}")
        return
    rj_ = load(rp)
    fx = bridge.motion_block(shot) or {}
    clip = os.path.join(vdir(video), str(fx.get("clip")))
    original = (motion_route(shot)[1] or {}).get("clip") == "original"
    if rj_.get("source_sha256") != r.get("video_sha256") or rj_.get("range_s") != [r["start_s"], r["end_s"]] \
            or rj_.get("masks") != ([] if original else fx.get("masks")) or bool(rj_.get("original")) != original:
        bad(f"{name}: reference.json was made from another clip, range or masks -- run shots.py reference again")
    if not os.path.exists(clip) or bridge.sha256_file(clip) != rj_.get("sha256"):
        bad(f"{name}: {fx.get('clip')} is missing or changed after shots.py reference")
    if rj_.get("text_left"):
        bad(f"{name}: OCR still reads text on the masked clip: {rj_['text_left']}")
    elif original and rj_.get("text_kept"):
        note(f"{name}: the {motion_route(shot)[0]} route sends the original clip; its text can stay in the output "
             f"({rj_['text_kept']}): check it at gate B")
    elif rj_.get("ocr") is None:
        note(f"{name}: no OCR engine: the masked clip's text was not read; look at it by eye")


def cmd_reference(video, only):
    """The input clip of each motion-copy reaction: checked, trimmed, masked, read back.
    The replace route (models.json routes.replace.clip "original") takes the original clip:
    trimmed to the range, at its own size, no mask."""
    plan = plan_of(video)
    vp = os.path.join(vdir(video), "video.json")
    if not os.path.exists(vp):
        sys.exit("no video.json")
    bmap = {b.get("id"): b for b in plan.get("beats") or []}
    shots = shot_files(video)
    n = 0
    for seg in load(vp).get("segments") or []:
        name = seg_name(seg.get("n"), str(seg.get("type", "")))
        if str(seg.get("type", "")).upper() != "X" or (only and name not in only):
            continue
        rb = [bmap[b] for b in seg.get("beat_ids") or [] if b in bmap and "reaction" in bmap[b]]
        r = bridge.motion_copy_ref(plan, rb[0]) if rb else None
        if not r:
            note(f"{name}: the written fallback (generation_input written, named by the user): no clip")
            continue
        shot = shots.get(name) or {}
        fx = bridge.motion_block(shot) or {}
        masks = fx.get("masks") if isinstance(fx.get("masks"), list) else []
        original = (motion_route(shot)[1] or {}).get("clip") == "original"
        if original:
            masks = []
        src = os.path.join(ROOT, r["video_path"])
        if not os.path.exists(src) or bridge.sha256_file(src) != r.get("video_sha256"):
            bad(f"{name}: {r['video_path']} is missing or does not match its video_sha256")
            continue
        if r.get("burned_in_text") and not masks and not original:
            bad(f"{name}: the reference carries burned-in text ({r['burned_in_text']!r}); write "
                "motion_copy.masks in the shot first")
            continue
        sdir = os.path.join(vdir(video), "segments", name, "source")
        os.makedirs(sdir, exist_ok=True)
        out = os.path.join(sdir, "reference.mp4")
        w, h = 1080, 1920
        fc, last = mask_filter(masks, w, h)
        base = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1[s0]"
        if original:
            # The clip as it is: its own size and frames, only cut to the range. A route with
            # pad_to_s (Kling asks 3 s or more) holds the last frame up to that length; the
            # take is trimmed back to the range at assembly.
            base = "[0:v]setsar=1[s0]"
            pad = (motion_route(shot)[1] or {}).get("pad_to_s") or 0
            if pad > r["end_s"] - r["start_s"]:
                base = f"[0:v]setsar=1,tpad=stop_mode=clone:stop_duration={pad - (r['end_s'] - r['start_s']) + 0.05:.3f}[s0]"
        fc = base + (";" + fc.replace("[0:v]", "[s0]", 1) if fc else "")
        last = last.replace("[0:v]", "[s0]") if fc != base else "[s0]"
        r_ = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{r['start_s']:.3f}", "-to", f"{r['end_s']:.3f}",
                             "-i", src, "-filter_complex", fc, "-map", last, "-an", "-c:v", "libx264", "-crf", "14",
                             *(["-t", f"{pad:.3f}"] if original and pad > r["end_s"] - r["start_s"] else []),
                             "-preset", "medium", "-pix_fmt", "yuv420p", "-r", "30", out],
                            capture_output=True, text=True)
        if r_.returncode != 0:
            bad(f"{name}: ffmpeg could not cut the reference: {r_.stderr[-400:]}")
            continue
        first = os.path.join(sdir, "first-frame.png")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", out, "-frames:v", "1", first], capture_output=True)
        if not os.path.exists(first):
            bad(f"{name}: ffmpeg could not write the clip's first frame")
            continue
        work = os.path.join(sdir, "ocr")
        os.makedirs(work, exist_ok=True)
        text = read_text(out, work)
        left = {t: x for t, x in (text or {}).items() if re.search(r"[A-Za-z0-9]{2,}", x)}
        json.dump({"_comment": "Written by shots.py reference: the motion-copy input of this X segment. "
                               "The research file is never attached; this copy is.",
                   "ref_id": r["id"], "source": r["video_path"], "source_sha256": r["video_sha256"],
                   "range_s": [r["start_s"], r["end_s"]], "masks": masks, "sha256": bridge.sha256_file(out),
                   "duration_s": bridge.probe(out)[0], "first_frame_sha256": bridge.sha256_file(first),
                   "ocr": text, "original": original or None,
                   "text_left": None if original else (left or None),
                   "text_kept": (left or None) if original else None},
                  open(os.path.join(sdir, "reference.json"), "w"), indent=2)
        if left and original:
            note(f"{name}: {os.path.relpath(out, ROOT)} is the original clip; its text stays in the input: {left}")
        elif left:
            bad(f"{name}: OCR still reads text on the masked clip: {left} -- add or widen a mask")
        elif text is None:
            note(f"{name}: no OCR engine: look at {os.path.relpath(out, ROOT)} by eye for text")
        else:
            good(f"{name}: {os.path.relpath(out, ROOT)} ({r['start_s']:g} to {r['end_s']:g} s of {r['post_id']}, "
                 f"{len(masks)} mask(s), no text read)")
        n += 1
    if not n and not PROBLEMS:
        note("no X segment by motion copy in video.json")
    finish()


def cmd_storyboard(video):
    try:
        import cv2, numpy as np
    except ImportError:
        sys.exit("the storyboard needs opencv: run it with .venv/bin/python3")
    plan = plan_of(video)
    tiles = []
    for name, shot in shot_files(video).items():
        for key, _, rel in kf_targets(shot, name):
            p = resolve(video, plan, rel)
            img = cv2.imread(p) if os.path.exists(p) else None
            if img is None:
                img = np.full((1920, 1080, 3), 40, np.uint8)
            img = cv2.resize(img, (360, 640))
            sv = shot.get("video") or {}
            label = f"{key}  {sv.get('duration_seconds')}s" + (f">{sv['trim_to_seconds']}s" if isinstance(sv.get("trim_to_seconds"), (int, float)) else "")
            cv2.rectangle(img, (0, 0), (360, 34), (0, 0, 0), -1)
            cv2.putText(img, label, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
            tiles.append(img)
    if not tiles:
        sys.exit("no shot files")
    cols = min(4, len(tiles))
    while len(tiles) % cols:
        tiles.append(np.full((640, 360, 3), 255, np.uint8))
    rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
    out = os.path.join(vdir(video), "keyframes", "storyboard.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cv2.imwrite(out, np.vstack(rows))
    print(f"storyboard: {os.path.relpath(out, ROOT)} ({len(tiles)} tile(s))")


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    cmd, video = a[0], a[1]
    only = None
    if "--only" in a:
        only = set(a[a.index("--only") + 1].split(","))
    elif len(a) > 2 and cmd in ("refs", "supplied", "reference"):
        only = {a[2]}
    {"check": lambda: cmd_check(video),
     "validate": lambda: cmd_validate(video),
     "refs": lambda: cmd_refs(video, only),
     "job": lambda: cmd_job(video, only),
     "verify": lambda: cmd_verify(video, only),
     "storyboard": lambda: cmd_storyboard(video),
     "supplied": lambda: cmd_supplied(video, only),
     "reference": lambda: cmd_reference(video, only)}.get(cmd, lambda: sys.exit(__doc__))()


if __name__ == "__main__":
    main()
