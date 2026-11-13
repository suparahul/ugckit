#!/usr/bin/env python3
"""Video planning: the checks, the review page and the lock of one planned character
video. Free, local: no generation, no network, no production state.

    video_plan.py catalogue [<slug>]                 taxonomy version and catalogue digest
    video_plan.py reactions <slug> [--grep <word>] [--job <hook job>]
                                                     the reaction library first (kept, then
                                                     proposed; library/reactions/), then the real
                                                     reaction posts in the workspace's research
                                                     that are not in it yet
    video_plan.py brief  <brief.json>                the brief against the taxonomy
    video_plan.py check  <plan.draft.json|plan.json> the planning contract (must pass to lock)
    video_plan.py review <plan.draft.json>           write REVIEW.md beside the draft, from the
                                                     exact draft and its brief.json
    video_plan.py ready  <plan.draft.json|plan.json> what production still needs: blocking
                                                     inputs, part-A dependencies, bridge
                                                     capabilities; then the bridge's own check.
                                                     --json also writes ready.json beside the file
                                                     (review writes it beside REVIEW.md): the Atlas
                                                     shows its lists at stage 2
    video_plan.py pin    <plan.draft.json>           fill each supplied asset's and reaction
                                                     reference's sha256 from its file (before
                                                     the review; it changes the digest)
    video_plan.py digest <plan json>                 the content digest the approval pins
    video_plan.py lock   <plan.draft.json> --digest <hex> --words "<the user's words>" --date YYYY-MM-DD
    video_plan.py lock   <plan.draft.json> --digest <hex> --dry-run
    video_plan.py lock   <plan.draft.json> --from-atlas      the user's "Approve plan" click in the Atlas
                                                     (a plan.approve line in apps/<slug>/production/log.jsonl
                                                     with this revision's digest) is the approval

The draft lives in apps/<slug>/production/video-plans/<video>/ with its brief.json. The
lock writes pipeline/character/<video>/plan.json and planning-approval.json and stops: it
never runs shots.py (which starts production state) and never edits a production file.
A lock refuses while the contract fails or a blocking input is missing. --dry-run writes
an unapproved plan (approved words null) so the user can see the handoff; production
refuses it at its approval check, as it must.

The contract is § 5 of the planning design (schema_version 2); the controlled values are
brain/video-patterns.json. The production bridge (scripts/character/bridge.py) owns the
production-side check; its digest and ours are the same function.
"""
import argparse, hashlib, json, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATTERNS = os.path.join(ROOT, "brain", "video-patterns.json")
SCHEMA = os.path.join(ROOT, "docs", "character", "plan.schema.json")
CAPS = os.path.join(ROOT, "scripts", "character", "capabilities.json")
sys.path.insert(0, os.path.join(ROOT, "scripts", "character"))
try:
    import demo  # the demo source of an app beat (scripts/character/demo.py)
except ImportError:  # the character pipeline is not installed: its check runs there
    demo = None
sys.path.insert(0, os.path.join(ROOT, "scripts", "reference"))
try:
    import reading as reading_mod  # the reading of a reference video (scripts/reference/reading.py)
except ImportError:
    reading_mod = None

MAX_WORDS_PER_S = 15 / 4        # the speech ceiling
READ_WORDS_PER_S = 3.0          # an overlay stays up words / 3 s
MIN_OVERLAY_S = 1.0
# The reason pin stores for a written reaction chosen with none (2026-10-21: the user's choice up front).
WRITTEN_DEFAULT = "the user chose the written route"
TOL = 0.05
# The hook text of a reaction hook (2026-10-23): up over the reaction and into the next beat,
# at least this long and never less than its reading time. A refusal, not a note.
HOOK_HOLD_S = 3.0
EDITORIAL_KEYS = ["objective", "distribution", "lane", "filming_format", "hook", "recipe_id",
                  "product", "app_presence", "proof", "close", "cast_kind", "narrator_ref",
                  "series", "comparison_mode", "experiment", "strategy_ref", "evidence_ids",
                  "taxonomy_version", "catalogue_digest"]
BEAT_KEYS = ["id", "role", "start_s", "end_s", "lines", "action", "performance", "framing",
             "layout", "app_on_screen", "screen_id", "viewer_must", "fact_refs",
             "source_asset_ids", "subject_ids", "set_id"]


def load(p):
    with open(p) as f:
        return json.load(f)


def taxonomy(slug=None):
    """The brain's patterns, plus the app's local candidates (ids local:<slug>:<id>, from a
    reference that fits none of the eight recipes: a video planned on one is an experiment)."""
    t = load(PATTERNS)
    pats = list(t["patterns"])
    local = os.path.join(ROOT, "apps", slug, "niche", "video", "patterns.json") if slug else None
    if local and os.path.exists(local):
        pats += [p for p in load(local).get("patterns") or [] if str(p.get("id", "")).startswith("local:")]
    t["_by_id"] = {p["id"]: p for p in pats}
    return t


def catalogue(slug=None):
    """(taxonomy_version, digest): the inbuilt catalogue plus the app's local overlay."""
    h = hashlib.sha256(open(PATTERNS, "rb").read())
    local = os.path.join(ROOT, "apps", slug, "niche", "video", "patterns.json") if slug else None
    if local and os.path.exists(local):
        h.update(open(local, "rb").read())
    return load(PATTERNS)["taxonomy_version"], "sha256:" + h.hexdigest()


def digest(plan):
    """The content digest: sha256 of the canonical JSON of the plan without `approved`.
    The same function as scripts/character/bridge.py digest; lock checks they agree."""
    body = {k: v for k, v in plan.items() if k != "approved"}
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def words(text):
    return len(str(text or "").split())


def norm(text):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", str(text or "").lower().replace("’", "'"))).strip()


def placeholders(obj, path=""):
    """Every string that still holds template text (<...>)."""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out += placeholders(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += placeholders(v, f"{path}[{i}]")
    elif isinstance(obj, str) and re.search(r"<[^>]*>", obj):
        out.append(path)
    return out


class Out:
    def __init__(self, quiet=False):
        self.bad, self.notes, self.quiet = [], [], quiet

    def no(self, m):
        self.bad.append(m)
        if not self.quiet:
            print(f"  ✗ {m}")

    def note(self, m):
        self.notes.append(m)
        if not self.quiet:
            print(f"  ! {m}")

    def ok(self, m):
        if not self.quiet:
            print(f"  ✓ {m}")


def brief_of(draft_path):
    p = os.path.join(os.path.dirname(os.path.abspath(draft_path)), "brief.json")
    return (load(p), p) if os.path.exists(p) else (None, p)


def name_in(text, names):
    t = norm(text).replace(" ", "")
    return any(n and n in t for n in names)


def app_names(plan, brief=None):
    names = {norm(plan.get("app")).replace(" ", "")}
    if brief and brief.get("product_name"):
        names.add(norm(brief["product_name"]).replace(" ", ""))
    return names - {""}


# ------------------------------------------------------------------------------- brief
def check_reference_block(ref, slug, out, plan=None):
    """A recreation's reference: the brief's source, or the plan's reference."""
    if reading_mod is None:
        out.no("scripts/reference/reading.py is missing: re-run install.sh")
        return None
    return reading_mod.check_reference(ref, slug, out.no, out.note, plan)


def check_brief(b, out):
    t = taxonomy(b.get("app"))
    S = t["slots"]
    for k in ("brief_version", "video_id", "app", "handle", "strategy_ref", "anatomy",
              "choices", "hook_alternatives", "selected_hook", "facts", "assets_needed",
              "screens_needed", "missing_inputs", "capability", "taxonomy_version", "catalogue_digest"):
        if k not in b:
            out.no(f"brief has no '{k}'")
    a = b.get("anatomy") or {}
    sr = b.get("strategy_ref") or {}
    if sr.get("disposition") not in S["strategy_disposition"]:
        out.no(f"strategy_ref.disposition {sr.get('disposition')!r}; one of {S['strategy_disposition']}")
    for slot, key in [("objective", "objective"), ("distribution", "distribution"), ("lane", "lane"),
                      ("app_presence", "app_presence"), ("close", "close"),
                      ("experiment_axis", None)]:
        if key and a.get(key) not in S[slot]:
            out.no(f"anatomy.{key} {a.get(key)!r}; one of {S[slot]}")
    ff = t["aliases"]["filming_format"].get(a.get("filming_format"), a.get("filming_format"))
    if ff not in S["filming_format"]:
        out.no(f"anatomy.filming_format {a.get('filming_format')!r}")
    hook = a.get("hook") or {}
    hp = t["_by_id"].get(hook.get("job_id"))
    if not hp or hp["kind"] != "hook":
        out.no(f"anatomy.hook.job_id {hook.get('job_id')!r} is not one of the twelve hook jobs")
    else:
        fill = hook.get("fill") or {}
        if set(fill) != set(hp["slots"]):
            out.no(f"hook {hp['id']} fills {sorted(hp['slots'])}; the brief fills {sorted(fill)}")
        for k, v in fill.items():
            if not isinstance(v, str) or not v.strip():
                out.no(f"hook fill slot {k} is empty")
        if ff and ff not in hp["allowed_formats"]:
            out.note(f"hook {hp['id']} is not listed for {ff}; say why in the choices")
    if hook.get("channel") not in S["hook_channel"]:
        out.no(f"anatomy.hook.channel {hook.get('channel')!r}")
    if not set(hook.get("framing") or []) <= set(S["hook_framing"]):
        out.no("anatomy.hook.framing outside the allowed modifiers")
    rp = t["_by_id"].get(a.get("recipe_id"))
    if not rp or rp["kind"] != "recipe":
        out.no(f"anatomy.recipe_id {a.get('recipe_id')!r} is not one of the eight recipes, nor a local "
               "candidate of this app")
    else:
        if str(rp["id"]).startswith("local:"):
            out.note(f"recipe {rp['id']} is a local candidate, not one of the eight: this video is an experiment")
        # The pairing is guidance (2026-10-21): the user's pick stands, with its reason in the choices.
        if a.get("lane") not in rp["allowed_lanes"]:
            out.note(f"recipe {rp['id']} is listed for lanes {rp['allowed_lanes']}, not {a.get('lane')!r}; say why in the choices")
        if ff not in rp["allowed_formats"]:
            out.note(f"recipe {rp['id']} is listed for formats {rp['allowed_formats']}, not {ff!r}; say why in the choices")
    pr = a.get("product") or {}
    if pr.get("role") not in S["product_role"] or pr.get("timing") not in S["product_timing"]:
        out.no("anatomy.product role or timing outside the controlled values")
    if not set(pr.get("name_locations") or []) <= set(S["name_location"]):
        out.no("anatomy.product.name_locations outside speech, overlay, caption, bio")
    if (a.get("proof") or {}).get("kind") not in S["proof"]:
        out.no("anatomy.proof.kind outside the controlled values")
    cast = a.get("cast") or {}
    if cast.get("kind") not in S["cast_kind"]:
        out.no("anatomy.cast.kind outside human, mascot, none")
    # Any length (2026-10-21): the bands are guidance, noted.
    lb = str(a.get("length_band"))
    ln = a.get("length_s")
    if not num(ln) or ln <= 0:
        out.no(f"anatomy.length_s {ln!r}: the video's length in seconds")
    elif lb not in S["length_band"]:
        out.note(f"anatomy.length_band {lb!r} is not one of the guidance bands {S['length_band']}; the length is {ln:g} s")
    else:
        lo, hi = (35, 60) if lb == "35-60" else (float(lb), float(lb))
        if not (lo - TOL <= ln <= hi + TOL):
            out.note(f"anatomy.length_s {ln:g} is outside the band {lb} (guidance)")
    alts = b.get("hook_alternatives") or []
    if not alts:
        out.no("no hook alternative: at least one, the selected hook")
    elif len(alts) > 3:
        out.note(f"{len(alts)} hook alternatives; three or fewer keep the choice clear")
    for h in alts:
        if h.get("job_id") != hook.get("job_id"):
            out.note(f"hook alternative {h.get('id')}: job {h.get('job_id')!r}, outside {hook.get('job_id')!r} (the user's choice)")
    if hook.get("channel") == "reaction":
        for h in alts:
            if h.get("channel") != "reaction":
                out.no(f"hook alternative {h.get('id')}: channel {h.get('channel')!r}; a reaction hook is never "
                       "spoken, every alternative is a text hook over the silent reaction")
        if "reaction_reference" not in b:
            out.no("a reaction hook names its reaction_reference (a real post and range), or null with a "
                   "missing input that blocks the lock")
        rr = b.get("reaction_reference")
        if rr is None and not any(m.get("id") == "reaction_reference" and m.get("blocks") == "lock"
                                  for m in b.get("missing_inputs") or []):
            out.no("no reaction_reference: the missing input 'reaction_reference' blocks the lock; "
                   "never write a made-up reaction")
        if rr is not None:
            for k in ("post_id", "platform", "handle", "post_dir", "video", "start_s", "end_s", "why"):
                if rr.get(k) in (None, ""):
                    out.no(f"reaction_reference has no '{k}'")
            if not (num(rr.get("start_s")) and num(rr.get("end_s")) and 0 <= rr["start_s"] < rr["end_s"]):
                out.no("reaction_reference: start_s and end_s, the exact range of the reaction")
            for k in ("post_dir", "video"):
                if rr.get(k) and not os.path.exists(os.path.join(ROOT, rr[k])):
                    out.no(f"reaction_reference.{k} {rr[k]} is not in the workspace")
            check_library_ref("reaction_reference", rr, rr.get("video"), out)
    if b.get("selected_hook") not in {h.get("id") for h in alts}:
        out.no(f"selected_hook {b.get('selected_hook')!r} is not one of the alternatives")
    check_row_fields(b, t, out)
    src = b.get("source")
    if src is not None:
        if (src or {}).get("kind") != "reading":
            out.no("source.kind is reading (a recreation's reference)")
        else:
            check_reference_block({k: src.get(k) for k in ("key", "reading", "sha256", "mode")}, b.get("app"), out)
    rc = ((b.get("strategy_ref") or {}).get("row_fields") or {}).get("recreate")
    if rc and (src or {}).get("mode") != rc:
        out.no(f"the row recreates its source ({rc}): the brief's source is that reading, mode {rc!r}")
    for c in b.get("choices") or []:
        if c.get("status") not in S["choice_status"]:
            out.no(f"choice {c.get('slot')}: status {c.get('status')!r}; one of {S['choice_status']}")
    for f in b.get("facts") or []:
        if not f.get("id") or not f.get("source"):
            out.no(f"fact {f.get('id')!r} has no source")
    for m in b.get("missing_inputs") or []:
        if not (m.get("id") and m.get("what") and m.get("owner")):
            out.no(f"missing input {m!r} needs id, what and owner")
    rows = demo.screen_rows(ROOT, b.get("app")) if demo else {}
    for sn in b.get("screens_needed") or []:
        ds, sid = sn.get("demo_source"), sn.get("screen_id")
        if ds is None:
            continue
        if ds not in ("recording", "still", "motion_design"):
            out.no(f"screen {sid}: demo_source {ds!r}; recording, still or motion_design")
        elif ds == "motion_design":
            if not str(sn.get("demo_source_reason") or "").strip():
                out.note(f"screen {sid}: motion design with no demo_source_reason (any reason is fine)")
            if sid in rows:
                out.note(f"screen {sid} is a real {rows[sid].get('kind') or 'recording'} in the library; motion design "
                         "instead is the user's choice (it looks more like an advert than the recording)")
    tv, cd = catalogue(b.get("app"))
    if b.get("taxonomy_version") != tv or b.get("catalogue_digest") != cd:
        out.no(f"the brief pins taxonomy {b.get('taxonomy_version')} / {str(b.get('catalogue_digest'))[:19]}…; "
               f"the catalogue is now {tv} / {cd[:19]}…: re-check the choices, then re-pin")
    for p in placeholders(b):
        out.no(f"brief: template text left at {p}")
    if not out.bad:
        out.ok(f"brief {b.get('video_id')}: {hook.get('job_id')} hook, {a.get('recipe_id')} recipe, "
               f"{ff}, {len(alts)} hook alternative(s), {len(b.get('missing_inputs') or [])} missing input(s)")


# The optional idea fields of a video row in the studio plan (production/PLAN.md: Video type, Hook,
# Hook job, Length). A filled cell is the user's decision: kept verbatim, status user. An empty one is
# null and video-plan chooses it. A brief written before these columns has no row_fields: nothing to check.
ROW_SLOTS = {"video_type": ("filming_format", "hook_channel"), "hook": ("hook_text",),
             "hook_job": ("hook_job",), "length": ("length_band", "length_s"), "recreate": ("reference_mode",)}


def check_row_fields(b, t, out):
    rf = (b.get("strategy_ref") or {}).get("row_fields")
    if rf is None:
        return
    a = b.get("anatomy") or {}
    hook = a.get("hook") or {}
    alts = {h.get("id"): h for h in b.get("hook_alternatives") or []}
    user = {c.get("slot") for c in b.get("choices") or [] if c.get("status") == "user"}
    for k in ROW_SLOTS:
        v = rf.get(k)
        if v in (None, ""):
            continue
        if not user & set(ROW_SLOTS[k]):
            out.no(f"the row's {k} {v!r} is the user's decision: a choice for {' or '.join(ROW_SLOTS[k])} with status user")
        if k == "video_type":
            ff = t["aliases"]["filming_format"].get(a.get("filming_format"), a.get("filming_format"))
            if v == "reaction" and hook.get("channel") != "reaction":
                out.no("the row's video type is reaction: anatomy.hook.channel must be reaction")
            elif v != "reaction" and t["aliases"]["filming_format"].get(v, v) != ff:
                out.no(f"the row's video type is {v!r}; anatomy.filming_format is {a.get('filming_format')!r}")
        elif k == "hook":
            if (alts.get("h1") or {}).get("text") != v or b.get("selected_hook") != "h1":
                out.no("the row's hook is h1, verbatim, and the selected hook")
        elif k == "hook_job" and hook.get("job_id") != v:
            out.no(f"the row's hook job is {v!r}; anatomy.hook.job_id is {hook.get('job_id')!r}")
        elif k == "length":
            band = str(v).replace("–", "-")
            if band in t["slots"]["length_band"]:
                if str(a.get("length_band")) != band:
                    out.no(f"the row's length is the band {band}; anatomy.length_band is {a.get('length_band')!r}")
            elif num(a.get("length_s")) is None or abs(float(band) - a["length_s"]) > TOL:
                out.no(f"the row's length is {band} s; anatomy.length_s is {a.get('length_s')!r}")


# -------------------------------------------------------------------------- the contract
def check_contract(plan, out, brief=None):
    t = taxonomy(plan.get("app"))
    S = t["slots"]
    if plan.get("schema_version") != 2:
        out.no("schema_version is 2 for a planned video")
    rev = plan.get("revision")
    if not isinstance(rev, int) or isinstance(rev, bool) or rev < 1:
        out.no("revision is a positive whole number")
    for k in ("video_id", "app", "handle", "characters", "format", "app_insertion", "script", "beats",
              "set", "outfit", "hero_strings", "source", "editorial", "overlays", "assets", "narrators"):
        if k not in plan:
            out.no(f"plan has no '{k}'")
    fmt = plan.get("format") or {}
    length = fmt.get("length_s")
    if fmt.get("dimension") != "9:16":
        out.no("format.dimension is 9:16")
    if not num(length) or length <= 0:
        out.no("format.length_s is a number of seconds")
        length = None
    if not isinstance(plan.get("app_insertion"), bool):
        out.no("app_insertion is true or false")
    for p in placeholders(plan):
        out.no(f"template text left at {p}; a locked plan has no placeholders (a missing value is null "
               "and is listed by `ready`)")

    ed = plan.get("editorial") or {}
    for k in EDITORIAL_KEYS:
        if k not in ed:
            out.no(f"editorial has no '{k}'")
    ff = t["aliases"]["filming_format"].get(ed.get("filming_format"), ed.get("filming_format"))
    for slot, key, val in [("objective", "objective", ed.get("objective")),
                           ("distribution", "distribution", ed.get("distribution")),
                           ("lane", "lane", ed.get("lane")), ("filming_format", "filming_format", ff),
                           ("app_presence", "app_presence", ed.get("app_presence")),
                           ("close", "close", ed.get("close")), ("cast_kind", "cast_kind", ed.get("cast_kind"))]:
        if val not in S[slot]:
            out.no(f"editorial.{key} {val!r}; one of {S[slot]}")
    hook = ed.get("hook") or {}
    hp = t["_by_id"].get(hook.get("job_id"))
    if not hp or hp["kind"] != "hook":
        out.no(f"editorial.hook.job_id {hook.get('job_id')!r} is not a hook job")
    if hook.get("channel") not in S["hook_channel"]:
        out.no(f"editorial.hook.channel {hook.get('channel')!r}")
    framing = hook.get("framing") or []
    if not set(framing) <= set(S["hook_framing"]):
        out.no("editorial.hook.framing outside the allowed modifiers")
    rp = t["_by_id"].get(ed.get("recipe_id"))
    if not rp or rp["kind"] != "recipe":
        out.no(f"editorial.recipe_id {ed.get('recipe_id')!r} is not a recipe")
        rp = None
    elif str(rp["id"]).startswith("local:") and (ed.get("experiment") or {}).get("axis") in (None, "none"):
        out.note(f"recipe {rp['id']} is a local candidate: name the experiment (editorial.experiment)")
    # A recreation: the plan carries the brief's reference, checked against its reading.
    bsrc = (brief or {}).get("source")
    if plan.get("reference") is not None:
        check_reference_block(plan["reference"], plan.get("app"), out, plan)
        if bsrc and (bsrc.get("reading"), bsrc.get("mode")) != (plan["reference"].get("reading"), plan["reference"].get("mode")):
            out.no("the plan's reference is not the brief's source (reading and mode)")
    elif bsrc:
        out.no("the brief recreates a reference: the plan carries it as reference {key, reading, sha256, mode}")
    elif ed.get("lane") not in rp["allowed_lanes"] or ff not in rp["allowed_formats"]:
        out.note(f"recipe {rp['id']} is listed for other lanes or formats than {ed.get('lane')!r} with {ff!r} "
                 "(the user's choice; the brief's choices say why)")
    pr = ed.get("product") or {}
    if pr.get("role") not in S["product_role"]:
        out.no(f"editorial.product.role {pr.get('role')!r}")
    if pr.get("timing") not in S["product_timing"]:
        out.no(f"editorial.product.timing {pr.get('timing')!r}")
    if not set(pr.get("name_locations") or []) <= set(S["name_location"]):
        out.no("editorial.product.name_locations outside speech, overlay, caption, bio")
    proof = ed.get("proof") or {}
    if proof.get("kind") not in S["proof"]:
        out.no(f"editorial.proof.kind {proof.get('kind')!r}")
    if proof.get("kind") == "sourced_fact" and not proof.get("fact_refs"):
        out.no("a sourced_fact proof names its fact_refs")
    if ed.get("comparison_mode") not in S["comparison_mode"] + [None]:
        out.no(f"editorial.comparison_mode {ed.get('comparison_mode')!r}")
    if rp and rp["id"] == "state_change" and not ed.get("comparison_mode"):
        out.no("state_change sets comparison_mode")
    exp = ed.get("experiment") or {}
    if exp.get("axis") not in S["experiment_axis"]:
        out.no(f"editorial.experiment.axis {exp.get('axis')!r}")
    elif exp.get("axis") != "none" and not exp.get("base_video_id"):
        out.no("an experiment names its base video")
    tv, cd = catalogue(plan.get("app"))
    if ed.get("taxonomy_version") != tv or ed.get("catalogue_digest") != cd:
        out.no("editorial pins an older catalogue: re-check the brief's choices against the current one, then re-pin")
    if "professional_basis" in framing and not proof.get("fact_refs") and not any(
            n.get("kind") == "supplied_speaker" and n.get("credential_ref") for n in plan.get("narrators") or []):
        out.no("professional_basis needs a verified supplied speaker or a sourced fact")

    # Cast and narrators.
    chars = plan.get("characters") or []
    for c in chars:
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*@v\d+", str(c)):
            out.no(f"character pin {c!r} is <character>@v<n>")
    pins = {str(c).split("@")[0] for c in chars}
    ck = ed.get("cast_kind")
    if ck == "none" and chars:
        out.no("cast_kind none, but characters are pinned")
    if ck in ("human", "mascot") and not chars:
        out.no(f"cast_kind {ck}, but no character is pinned")
    narrators = {n.get("id"): n for n in plan.get("narrators") or []}
    for nid, n in narrators.items():
        if n.get("kind") not in ("character", "supplied_speaker", "original_synthetic"):
            out.no(f"narrator {nid}: kind {n.get('kind')!r}")
        if n.get("kind") != "supplied_speaker" and n.get("credential_ref"):
            out.no(f"narrator {nid}: only a supplied, verified speaker carries a credential")
    if ed.get("narrator_ref") is not None and ed["narrator_ref"] not in narrators:
        out.no(f"editorial.narrator_ref {ed['narrator_ref']!r} is not in narrators[]")

    # Assets.
    assets = {}
    for a in plan.get("assets") or []:
        if not a.get("id") or a["id"] in assets:
            out.no(f"asset id {a.get('id')!r} is missing or used twice")
            continue
        assets[a["id"]] = a
        if a.get("kind") not in ("clip", "still", "screen", "audio"):
            out.no(f"asset {a['id']}: kind {a.get('kind')!r}")
        if a.get("path") and os.path.isabs(a["path"]):
            out.no(f"asset {a['id']}: path is relative to the workspace")

    # Beats.
    lines = {l.get("id"): l for l in plan.get("script") or []}
    for lid, l in lines.items():
        if l.get("speaker") not in pins | {"vo"}:
            out.no(f"line {lid}: speaker {l.get('speaker')!r} is a pinned character or 'vo'")
        if not str(l.get("line") or "").strip():
            out.no(f"line {lid}: no words")
    names = app_names(plan, brief)
    beats = plan.get("beats") or []
    heroes = plan.get("hero_strings") or {}
    carried, roles, t_end, ids = {}, [], 0.0, set()
    app_beats = []
    for i, b in enumerate(beats, 1):
        bid = b.get("id") or f"#{i}"
        for k in BEAT_KEYS:
            if k not in b:
                out.no(f"beat {bid}: no '{k}'")
        if bid in ids:
            out.no(f"beat id {bid} used twice")
        ids.add(bid)
        s, e = b.get("start_s"), b.get("end_s")
        if not (num(s) and num(e) and e > s):
            out.no(f"beat {bid}: start_s and end_s are numbers, end after start")
            continue
        if abs(s - t_end) > TOL:
            out.no(f"beat {bid} starts at {s:g} s; the beat before ends at {t_end:g} s")
        t_end = e
        roles.append(b.get("role"))
        perf, fr, lay = b.get("performance"), b.get("framing"), b.get("layout")
        if perf not in S["performance"]:
            out.no(f"beat {bid}: performance {perf!r}")
        if fr not in S["framing"]:
            out.no(f"beat {bid}: framing {fr!r}")
        if fr == "app_screen" and not (b.get("app_on_screen") and lay == "sequence"):
            out.no(f"beat {bid}: framing app_screen is a full-screen app beat (app_on_screen, layout sequence)")
        if b.get("app_on_screen") and lay == "sequence" and not (b.get("source_asset_ids") or []) and fr != "app_screen":
            out.note(f"beat {bid}: a full-screen app beat has framing app_screen")
        if lay not in S["layout"]:
            out.no(f"beat {bid}: layout {lay!r}")
        if b.get("media_origin") not in S["media_origin"] + [None]:
            out.no(f"beat {bid}: media_origin {b.get('media_origin')!r}")
        if not str(b.get("action") or "").strip():
            out.no(f"beat {bid}: no action (what the viewer sees)")
        bl = b.get("lines") or []
        for lid in bl:
            if lid not in lines:
                out.no(f"beat {bid}: line {lid} is not in the script")
            elif lid in carried:
                out.no(f"line {lid} is in beats {carried[lid]} and {bid}; a line belongs to one beat")
            carried.setdefault(lid, bid)
        n = sum(words(lines[l]["line"]) for l in bl if l in lines)
        if n / (e - s) > MAX_WORDS_PER_S + 1e-9:
            out.note(f"beat {bid}: {n} words in {e - s:g} s, over 15 words per 4 s: it may sound rushed (the user's choice)")
        elif n and n / (e - s) > 3.4:
            out.note(f"beat {bid}: {n} words in {e - s:g} s is near the ceiling; no room for a pause")
        if perf == "silent_action" and bl:
            out.no(f"beat {bid}: a silent action carries no line")
        if perf in ("on_camera", "voiceover") and not bl:
            out.no(f"beat {bid}: {perf} carries its line")
        if perf == "on_camera" and fr != "face":
            out.no(f"beat {bid}: speech on camera shows the face")
        if perf == "voiceover" and not (b.get("narrator_ref") or ed.get("narrator_ref")):
            out.no(f"beat {bid}: a voiceover binds a narrator")
        nar = narrators.get(b.get("narrator_ref") or ed.get("narrator_ref"))
        # A mascot is not lip-synced; its narration can be a synthetic voice-over (as the bridge).
        if perf == "voiceover" and nar and nar.get("kind") == "original_synthetic" and fr == "face" \
                and ck != "mascot":
            out.no(f"beat {bid}: a synthetic narrator never speaks over a visible human face")
        src = b.get("source_asset_ids") or []
        for aid in src:
            if aid not in assets:
                out.no(f"beat {bid}: asset {aid} is not in assets[]")
        generated = not src and lay == "sequence"
        if generated and fr == "face" and ck not in ("human", "mascot") and not b.get("app_on_screen"):
            if plan.get("quick_test") is True:
                # The quick test (AGENTS.md § QUICK START): a face from words alone, on the text
                # route, never posted. The one plan with no pinned cast for a face.
                out.note(f"beat {bid}: the quick test: a face described in words, no pinned character")
            else:
                out.no(f"beat {bid}: a generated face needs a pinned cast")
        if b.get("app_on_screen"):
            app_beats.append(b)
            if not plan.get("app_insertion"):
                out.no(f"beat {bid} shows the app; app_insertion is false")
            if not b.get("screen_id"):
                out.no(f"beat {bid} shows the app and names no screen_id")
            if b.get("viewer_must") not in S["viewer_task"]:
                out.no(f"beat {bid}: viewer_must is read, recognise or believe")
            if b.get("viewer_must") == "read" and b.get("screen_id") not in heroes:
                out.no(f"beat {bid}: the viewer reads screen {b.get('screen_id')}; hero_strings has no entry "
                       "(null until the real screen is indexed)")
        if demo and (b.get("app_on_screen") or b.get("demo_source") or b.get("screen_story")):
            demo.check_beat(ROOT, plan, b, demo.screen_rows(ROOT, plan.get("app")), out.no, out.note)
        texts = [lines[l]["line"] for l in bl if l in lines]
        if any(re.search(r"\d", x) for x in texts) and not b.get("fact_refs") and not b.get("app_on_screen"):
            out.no(f"beat {bid}: a number is said; it needs fact_refs or the real screen")
        if (b.get("repeat_group") is not None) and not isinstance(b.get("item_index"), int):
            out.no(f"beat {bid}: a repeated item has its item_index")
    if length and abs(t_end - length) > TOL:
        out.no(f"the beats end at {t_end:g} s; the length is {length:g} s")
    for lid in lines:
        if lid not in carried:
            out.no(f"line {lid} is in no beat")

    # The recipe, in order: guidance (2026-10-21), noted; the user's structure stands.
    if rp:
        order = [s_["role"] for s_ in rp["slots"]]
        rep = {s_["role"] for s_ in rp["slots"] if s_.get("repeat")}
        comp = []
        for r in roles:
            if comp and comp[-1] == r:
                if r not in rep:
                    out.note(f"role {r} repeats; {rp['id']} has one {r} beat")
                continue
            comp.append(r)
        last = -1
        for r in comp:
            if r not in order:
                out.note(f"role {r!r} is not a beat of {rp['id']} ({' → '.join(order)})")
                continue
            if order.index(r) <= last:
                out.note(f"role {r} is out of the order of {rp['id']} ({' → '.join(order)})")
            last = max(last, order.index(r))
        for s_ in rp["slots"]:
            if s_["required"] and s_["role"] not in comp:
                out.note(f"{rp['id']} usually has a {s_['role']} beat; this plan has none")

    # The app and its name.
    pres = ed.get("app_presence")
    if pres == "none" and app_beats:
        out.no("app_presence none, but beats show the app")
    if pres not in (None, "none") and not app_beats:
        out.no(f"app_presence {pres}, but no beat shows the app")
    if plan.get("app_insertion") and not app_beats:
        out.no("app_insertion true, but no beat shows the app")
    if pr.get("role") == "absent" and (app_beats or pr.get("speech_count")):
        out.no("product role absent, but the app is shown or named")
    spoken = [lid for lid, l in lines.items() if name_in(l.get("line"), names)]
    if len(spoken) != (pr.get("speech_count") or 0):
        out.no(f"the app is said in {len(spoken)} line(s) ({', '.join(spoken) or 'none'}); "
               f"product.speech_count is {pr.get('speech_count')}")
    if bool(spoken) != ("speech" in (pr.get("name_locations") or [])):
        out.no("product.name_locations says speech only when a line says the name")
    ovs = plan.get("overlays") or []
    named_ov = [o.get("id") for o in ovs if name_in(o.get("text"), names)]
    if bool(named_ov) != ("overlay" in (pr.get("name_locations") or [])):
        out.no("product.name_locations says overlay only when an overlay names the app")
    if beats and pr.get("timing") != "opening":
        b0 = beats[0]
        first = [lines[l]["line"] for l in b0.get("lines") or [] if l in lines]
        first += [o.get("text") for o in ovs if num(o.get("start_s")) and o["start_s"] < (b0.get("end_s") or 0)]
        if any(name_in(x, names) for x in first) or b0.get("app_on_screen"):
            out.no("the app is in the first beat, but product timing is not 'opening'")
    if pr.get("timing") == "absent" and app_beats:
        out.no("product timing absent, but beats show the app")

    # Overlays.
    seen = set()
    series = ed.get("series") if isinstance(ed.get("series"), dict) else None
    hero_norm = {norm(v) for v in heroes.values() if v}
    first_end = (beats[0].get("end_s") or 0) if beats else 0
    reaction_hook = ((ed.get("hook") or {}).get("channel")) == "reaction"
    for o in ovs:
        oid = o.get("id")
        if not oid or oid in seen:
            out.no(f"overlay id {oid!r} is missing or used twice")
        seen.add(oid)
        if o.get("role") not in S["overlay_role"]:
            out.no(f"overlay {oid}: role {o.get('role')!r}")
        if o.get("placement") not in S["overlay_placement"]:
            out.no(f"overlay {oid}: placement {o.get('placement')!r}; never the caption band")
        s, e = o.get("start_s"), o.get("end_s")
        if not (num(s) and num(e) and 0 <= s < e and (not length or e <= length + TOL)):
            out.no(f"overlay {oid}: start_s and end_s inside the video")
            continue
        need = max(MIN_OVERLAY_S, words(o.get("text")) / READ_WORDS_PER_S)
        # A segment's overlay that runs to its end continues in the parent video, checked there.
        runs_on = plan.get("segment_of") is not None and length and abs(e - length) <= TOL
        if reaction_hook and o.get("role") == "hook" and s < first_end:
            # The hook text of a reaction hook: read while the reaction plays and after it (2026-10-23).
            need = max(HOOK_HOLD_S, need)
            if e - s < need - 1e-6 and not runs_on:
                out.no(f"overlay {oid}: {words(o.get('text'))} words for {e - s:g} s; the hook of a reaction hook "
                       f"stays up {need:.1f} s (at least {HOOK_HOLD_S:g} s, and its reading time at "
                       f"{READ_WORDS_PER_S:g} words a second)")
            if len(beats) > 1 and e <= first_end + TOL and not runs_on:
                out.no(f"overlay {oid}: ends at {e:g} s with the reaction; the hook text continues into the second "
                       f"beat ({beats[1].get('id')}, from {beats[1].get('start_s')} s)")
        elif e - s < need - 1e-6:
            out.note(f"overlay {oid}: {words(o.get('text'))} words for {e - s:g} s; reading it takes {need:.1f} s "
                     "(the user's choice: some viewers will not finish it)")
        if norm(o.get("text")) in hero_norm:
            out.no(f"overlay {oid}: the app's real words come from the real screen, never an overlay")
        if re.search(r"\d", str(o.get("text"))) and o.get("role") not in ("day_counter", "step_label") \
                and not o.get("fact_refs"):
            out.no(f"overlay {oid}: a number on screen needs fact_refs")
        if o.get("role") == "day_counter" and not series:
            out.note(f"overlay {oid}: a day counter outside a progress_log series (the user's choice)")
    if (str(hook.get("channel", "")).startswith("text") or hook.get("channel") == "reaction") and beats and not any(
            o.get("role") == "hook" and num(o.get("start_s")) and o["start_s"] < (beats[0].get("end_s") or 0)
            for o in ovs):
        out.no(f"hook channel {hook.get('channel')}: a hook overlay starts in the first beat")
    if hook.get("channel") in ("spoken", "spoken_visual") and beats and not beats[0].get("lines"):
        out.no(f"hook channel {hook.get('channel')}: the first beat speaks")

    check_reaction(plan, beats, hook, ck, out)

    # Facts named against the brief.
    if brief is not None:
        known = {f.get("id") for f in brief.get("facts") or []}
        used = set(proof.get("fact_refs") or [])
        for b in beats:
            used |= set(b.get("fact_refs") or [])
        for o in ovs:
            used |= set(o.get("fact_refs") or [])
        for f in sorted(used - known):
            out.no(f"fact {f} is not in the brief's facts")
    if not out.bad:
        out.ok(f"contract: {len(beats)} beats over {t_end:g} s, {len(lines)} line(s), {len(ovs)} overlay(s), "
               f"{len(assets)} asset(s); {rp['id'] if rp else '?'} in order")


# A reaction hook (user decision, 2026-10-03): never spoken, never invented. Motion copy, the
# one default of every reaction with a reference (founder, 2026-10-19): the handle's approved
# character, in a first frame made from the clip's, is moved by the reference clip, trimmed to
# its range. The written expression beats are the review checklist; the written route (no
# clip) is only a fallback the user names after a failed motion take.
RX_REF_KEYS = ["id", "post_id", "platform", "handle", "post_dir", "video_path", "video_sha256",
               "start_s", "end_s", "notes_ref", "generation_input", "burned_in_text"]
# permission_ref is optional and never required (founder, 2026-10-04).
RX_INPUT = ("motion_copy", "written")
# The names before 2026-10-19, read and never rewritten (a locked plan keeps its digest), and
# only in a plan approved before then (bridge.old_names_allowed): a draft uses the new names.
RX_OLD = {"face_replace": "motion_copy", "none": "written"}
RX_OLD_UNTIL = "2026-10-19"


def rx_mode(r):
    """motion_copy or written (scripts/character/bridge.py ref_mode): a missing or null
    generation_input is motion_copy; false and the old names are read as before."""
    g = (r or {}).get("generation_input")
    if g is False:
        return "written"
    return "motion_copy" if g is None else RX_OLD.get(g, g)
RX_KEYS = ["ref_id", "framing", "camera_distance", "expression_beats"]
RX_STEP_KEYS = ["start_s", "end_s", "ref_s", "face", "eyes", "head"]


def library():
    """The workspace's reaction library (scripts/planning/reactions.py): {id: entry}."""
    p = os.path.join(ROOT, "library", "reactions", "reactions.json")
    return (load(p).get("entries") or {}) if os.path.exists(p) else {}


def check_library_ref(where, r, video, out):
    """A reference picked from the reaction library names its entry in `library_id`: the entry
    exists and is not retired, and the reference is its post and its range, or says in
    `library_differs` why the range differs."""
    lid = r.get("library_id")
    if not lid:
        return
    e = library().get(lid)
    if not e:
        out.no(f"{where}: library_id {lid} is not in library/reactions/reactions.json")
        return
    if e.get("status") == "retired":
        out.no(f"{where}: library entry {lid} is retired; pick another")
    s = e.get("source") or {}
    if str(r.get("post_id")) != str(s.get("post_id")) or (video and video != s.get("video")):
        out.no(f"{where}: post {r.get('post_id')} is not the post of library entry {lid} ({s.get('post_id')})")
    if (r.get("start_s"), r.get("end_s")) != (e.get("start_s"), e.get("end_s")) and not r.get("library_differs"):
        out.no(f"{where}: range {r.get('start_s')}–{r.get('end_s')} s is not the library entry's "
               f"{e.get('start_s')}–{e.get('end_s')} s; copy it, or say why in library_differs")
    if r.get("video_sha256") and s.get("video_sha256") and r["video_sha256"] != s["video_sha256"]:
        out.no(f"{where}: video_sha256 is not the library entry's: the post's video changed")


def reaction_beats(plan):
    """The beats that perform a reaction: each beat with a `reaction` key, and the first
    beat of a reaction hook."""
    beats = plan.get("beats") or []
    ch = ((plan.get("editorial") or {}).get("hook") or {}).get("channel")
    return [b for i, b in enumerate(beats) if "reaction" in b or (i == 0 and ch == "reaction")]


def check_reaction(plan, beats, hook, ck, out):
    refs = {}
    for r in plan.get("reaction_refs") or []:
        rid = r.get("id")
        if not rid or rid in refs:
            out.no(f"reaction ref {rid!r} is missing or used twice")
            continue
        refs[rid] = r
        for k in RX_REF_KEYS:
            if k not in r:
                out.no(f"reaction ref {rid}: no '{k}'")
        if not (r.get("post_id") and r.get("post_dir") and r.get("video_path")):
            out.no(f"reaction ref {rid}: a real post: post_id, post_dir and video_path")
        if any(os.path.isabs(str(r.get(k) or "")) for k in ("post_dir", "video_path", "notes_ref")):
            out.no(f"reaction ref {rid}: paths are relative to the workspace")
        if not (num(r.get("start_s")) and num(r.get("end_s")) and 0 <= r["start_s"] < r["end_s"]):
            out.no(f"reaction ref {rid}: start_s and end_s are the exact range of the reaction in the post")
        g = r.get("generation_input")
        if (g is False or g in RX_OLD) and not str((plan.get("approved") or {}).get("date") or "9") < RX_OLD_UNTIL:
            out.no(f"reaction ref {rid}: generation_input {g!r} is the name before {RX_OLD_UNTIL}; "
                   f"write \"{rx_mode(r)}\"")
        elif rx_mode(r) not in RX_INPUT:
            out.no(f"reaction ref {rid}: generation_input is \"motion_copy\" (the default, founder "
                   "2026-10-19) or \"written\"")
        elif r.get("generation_input") == "written" and not r.get("written_reason"):
            out.note(f"reaction ref {rid}: \"written\", chosen up front with no written_reason: `pin` stores "
                     f"{WRITTEN_DEFAULT!r}. Motion copy is the default")
        check_library_ref(f"reaction ref {rid}", r, r.get("video_path"), out)
    if hook.get("channel") == "reaction" and beats:
        b0 = beats[0]
        if b0.get("lines") or b0.get("performance") != "silent_action":
            out.no(f"beat {b0.get('id')}: a reaction hook is never spoken; the first beat is a silent_action "
                   "with no line and no voice-over, the hook is a text overlay")
        r0 = refs.get((b0.get("reaction") or {}).get("ref_id")) if isinstance(b0.get("reaction"), dict) else None
        # A motion copy takes the clip's framing; a visible face is not needed (founder, 2026-10-19).
        if b0.get("framing") != "face" and not (r0 and rx_mode(r0) == "motion_copy"):
            out.no(f"beat {b0.get('id')}: a written reaction hook shows the reacting face")
        if ck not in ("human", "mascot"):
            out.no("a reaction hook needs a pinned cast; the face is the handle's approved character")
        if "reaction" not in b0:
            out.no(f"beat {b0.get('id')}: a reaction beat records its reference performance in 'reaction' "
                   "(null only while no reference is found; `ready` then blocks)")
    used = set()
    for b in reaction_beats(plan):
        bid, rx = b.get("id"), b.get("reaction")
        if b.get("lines") or b.get("performance") != "silent_action":
            out.no(f"beat {bid}: a reaction is silent: no line, no voice-over")
        if rx is None:
            continue
        if not isinstance(rx, dict):
            out.no(f"beat {bid}: reaction is an object or null")
            continue
        for k in RX_KEYS:
            if not rx.get(k):
                out.no(f"beat {bid}: reaction has no '{k}'")
        r = refs.get(rx.get("ref_id"))
        if not r:
            out.no(f"beat {bid}: reaction {rx.get('ref_id')!r} is not in reaction_refs; a reaction without a "
                   "real reference post is made up, and is never written")
            continue
        used.add(r["id"])
        if rx_mode(r) == "motion_copy":
            rng = (r.get("end_s") or 0) - (r.get("start_s") or 0)
            if num(b.get("start_s")) and num(b.get("end_s")) and abs((b["end_s"] - b["start_s"]) - rng) > TOL:
                out.no(f"beat {bid}: {b['end_s'] - b['start_s']:g} s; a motion-copy beat lasts its clip, "
                       f"{rng:g} s ({r['id']} {r.get('start_s')}–{r.get('end_s')} s), at normal speed")
            if b.get("set_id"):
                out.no(f"beat {bid}: a motion-copy beat has no set_id; its first frame is made from the clip's")
        steps = rx.get("expression_beats") or []
        t = b.get("start_s")
        for j, st in enumerate(steps, 1):
            for k in RX_STEP_KEYS:
                if st.get(k) in (None, "", []):
                    out.no(f"beat {bid}: expression beat {j} has no '{k}'")
            s, e = st.get("start_s"), st.get("end_s")
            if not (num(s) and num(e) and e > s):
                out.no(f"beat {bid}: expression beat {j}: start_s and end_s, end after start")
                continue
            if num(t) and abs(s - t) > TOL:
                out.no(f"beat {bid}: expression beat {j} starts at {s:g} s; the one before ends at {t:g} s")
            t = e
            rs = st.get("ref_s")
            if not (isinstance(rs, list) and len(rs) == 2 and all(num(x) for x in rs) and rs[0] < rs[1]
                    and num(r.get("start_s")) and num(r.get("end_s"))
                    and r["start_s"] - TOL <= rs[0] and rs[1] <= r["end_s"] + TOL):
                out.no(f"beat {bid}: expression beat {j}: ref_s is the [start, end] it copies, inside the "
                       f"reference range of {r['id']}")
        if steps and num(t) and num(b.get("end_s")) and abs(t - b["end_s"]) > TOL:
            out.no(f"beat {bid}: the expression beats end at {t:g} s; the beat ends at {b['end_s']:g} s")
    for rid in refs:
        if rid not in used:
            out.note(f"reaction ref {rid} is performed by no beat")


# ------------------------------------------------------------------------------- ready
def capabilities_needed(plan):
    """{capability id: [why]} that production must have for this plan."""
    need = {}
    assets = {a.get("id"): a for a in plan.get("assets") or []}
    ed = plan.get("editorial") or {}

    def add(k, why):
        need.setdefault(k, []).append(why)
    for b in plan.get("beats") or []:
        src = b.get("source_asset_ids") or []
        if any((assets.get(a) or {}).get("kind") in ("clip", "still", "audio") for a in src):
            add("bridge.C", f"beat {b.get('id')}: supplied media")
        generated = not src and b.get("layout") == "sequence"
        if generated and not b.get("app_on_screen") and b.get("framing") != "face":
            add("bridge.B", f"beat {b.get('id')}: generated {b.get('framing')} action")
        if b.get("performance") == "voiceover":
            add("bridge.narration", f"beat {b.get('id')}: voiceover")
        if b.get("layout") != "sequence":
            add("bridge.composition", f"beat {b.get('id')}: {b.get('layout')}")
    rx_in = {r.get("id"): rx_mode(r) for r in plan.get("reaction_refs") or []}
    for b in reaction_beats(plan):
        add("bridge.reaction", f"beat {b.get('id')}: a silent reaction from a reference reaction")
        if rx_in.get((b.get("reaction") or {}).get("ref_id")) == "motion_copy":
            add("bridge.motion_copy", f"beat {b.get('id')}: the character moved by the reference clip")
    if plan.get("overlays"):
        add("bridge.composition", f"{len(plan['overlays'])} timed overlay(s)")
    if ed.get("filming_format") == "live_use" or any(a.get("paired_input_ref") for a in assets.values()):
        add("bridge.live", "a real input paired with its app recording")
    for b in plan.get("beats") or []:
        if b.get("demo_source") == "motion_design":
            add("bridge.motion_design", f"beat {b.get('id')}: the app's real screens rebuilt in code and rendered")
    return need


def readiness(plan, plan_path):
    """(blocking, dependencies): what the lock and production still need. Never changes a file."""
    block, dep = [], []
    hd = os.path.join(ROOT, "apps", str(plan.get("app")), "handles", str(plan.get("handle")).lstrip("@"))
    # Real screens and their hero strings.
    sp = os.path.join(ROOT, "apps", str(plan.get("app")), "screens", "screens.json")
    rows = {r.get("id"): r for r in (load(sp).get("screens") or [])} if os.path.exists(sp) else {}
    designed = {b.get("screen_id") for b in plan.get("beats") or [] if b.get("demo_source") == "motion_design"}
    for b in plan.get("beats") or []:
        sid = b.get("screen_id")
        if b.get("app_on_screen") and sid and sid not in rows and sid not in designed:
            block.append(f"screen {sid}: not in apps/{plan.get('app')}/screens/screens.json (record it, then `screens`; "
                         "or, with no recording, motion design: demo_source motion_design and its screen_story)")
    for sid, h in (plan.get("hero_strings") or {}).items():
        if sid in designed:
            continue
        if not h:
            block.append(f"hero string of {sid}: copied from the real screen once it is indexed")
        elif sid in rows and norm((rows[sid].get("hero") or {}).get("text")) != norm(h):
            block.append(f"hero string of {sid}: the plan says {h!r}; the real screen says "
                         f"{(rows[sid].get('hero') or {}).get('text')!r}")
    # Supplied files.
    for a in plan.get("assets") or []:
        aid = a.get("id")
        p = a.get("path")
        if not p:
            block.append(f"asset {aid}: no file yet ({a.get('kind')}, {a.get('origin')})")
        elif not os.path.exists(os.path.join(ROOT, p)):
            block.append(f"asset {aid}: {p} is not on disk")
        elif not a.get("sha256"):
            block.append(f"asset {aid}: no sha256 (video_plan.py pin, then review again)")
        if a.get("origin") in ("user_supplied", "licensed", "permitted_reference", "verified_expert") \
                and not a.get("permission_ref"):
            block.append(f"asset {aid}: no permission_ref")
        pr = a.get("paired_input_ref")
        if pr and not (num(pr.get("input_t_s")) and num(pr.get("output_t_s"))):
            block.append(f"asset {aid}: the input and output times are measured on the real capture")
    # The reference reaction: a real post on disk, never a made-up performance.
    refs = {r.get("id"): r for r in plan.get("reaction_refs") or []}
    for b in reaction_beats(plan):
        if not (b.get("reaction") or {}).get("ref_id"):
            block.append(f"beat {b.get('id')}: no reference reaction. video-plan picks a real one from the "
                         f"workspace's research (`video_plan.py reactions {plan.get('app')}`); the performance "
                         "is never made up")
    for rid, r in refs.items():
        vp = r.get("video_path")
        if not r.get("post_dir") or not os.path.isdir(os.path.join(ROOT, r["post_dir"])):
            block.append(f"reaction ref {rid}: post {r.get('post_id')} is not in the workspace ({r.get('post_dir')})")
        elif not vp or not os.path.exists(os.path.join(ROOT, vp)):
            block.append(f"reaction ref {rid}: the video of post {r.get('post_id')} is not downloaded ({vp})")
        elif not r.get("video_sha256"):
            block.append(f"reaction ref {rid}: no video_sha256 (video_plan.py pin, then review again)")
        elif r["video_sha256"] != sha256_file(os.path.join(ROOT, vp)):
            block.append(f"reaction ref {rid}: {vp} changed since it was pinned")
        # Burned-in text in the clip is not a dependency (2026-10-21): the motion routes take only the
        # motion (shots.py masks it before generation), and the written route takes no clip. Only the
        # replace route sends the original clip; shots.py reference notes that there, where the route is known.
    # Facts, against the brief.
    brief, _ = brief_of(plan_path)
    if brief:
        facts = {f.get("id"): f for f in brief.get("facts") or []}
        used = set((plan.get("editorial") or {}).get("proof", {}).get("fact_refs") or [])
        for b in plan.get("beats") or []:
            used |= set(b.get("fact_refs") or [])
        for f in sorted(used):
            if f in facts and not facts[f].get("verified"):
                block.append(f"fact {f}: not verified against its source ({facts[f].get('source')})")
    # Part A: characters, world, narrators.
    for c in plan.get("characters") or []:
        cid, ver = (str(c).split("@") + [""])[:2]
        cp = os.path.join(hd, "characters", cid, "creator.json")
        if not os.path.exists(cp):
            dep.append(f"character {c}: no creator.json (part A: persona-identity, character-voice)")
        else:
            cr = load(cp)
            if cr.get("version") != ver or cr.get("status") != "live":
                dep.append(f"character {c}: creator.json is {cr.get('version')} {cr.get('status')}; production needs {ver} live")
    wp = os.path.join(hd, "world.json")
    world = load(wp) if os.path.exists(wp) else {}
    subs = {s.get("id"): s for s in world.get("fixed_subjects") or []}
    sets = {s.get("id") for s in world.get("sets") or []}
    want_sets = set((plan.get("set") or {}).values()) | {b.get("set_id") for b in plan.get("beats") or [] if b.get("set_id")}
    for s in sorted(want_sets - sets):
        dep.append(f"set {s}: not in {os.path.relpath(wp, ROOT)}")
    for b in plan.get("beats") or []:
        for sid in b.get("subject_ids") or []:
            if sid not in subs and not sid.startswith("source:"):
                dep.append(f"subject {sid} (beat {b.get('id')}): not a fixed subject of {os.path.relpath(wp, ROOT)}")
    for n in plan.get("narrators") or []:
        if n.get("kind") == "original_synthetic":
            m = re.fullmatch(r"([a-z0-9][a-z0-9._-]*)@v(\d+)", str(n.get("voice_ref") or ""))
            npth = os.path.join(hd, "narrators", m.group(1), "narrator.json") if m else None
            if not npth or not os.path.exists(npth) or load(npth).get("status") != "live":
                dep.append(f"narrator {n.get('id')}: voice {n.get('voice_ref')!r} has no live narrator file "
                           "(character-voice, narrator mode)")
    # Production capabilities.
    caps = load(CAPS) if os.path.exists(CAPS) else None
    if caps is not None and "bridge.motion_copy" not in caps:
        caps["bridge.motion_copy"] = caps.get("bridge.face_replace")   # its name before 2026-10-19
    for k, why in sorted(capabilities_needed(plan).items()):
        if caps is None:
            dep.append(f"{k}: production has not declared it (scripts/character/capabilities.json is absent); "
                       f"needed by {'; '.join(why)}")
        elif not caps.get(k):
            dep.append(f"{k}: not runnable yet; needed by {'; '.join(dict.fromkeys(why))}")
    approved = (plan.get("approved") or {}).get("words")
    if os.path.basename(plan_path) == "plan.json" and not approved:
        block.append("the plan is not approved: the user's words and date (a dry run)")
    return list(dict.fromkeys(block)), list(dict.fromkeys(dep))


def bridge_check(plan):
    """Run the production bridge's own plan check, when it is installed. Returns its
    problems; prints them under its own heading."""
    bp = os.path.join(ROOT, "scripts", "character")
    if not os.path.exists(os.path.join(bp, "bridge.py")):
        print("  ! the production bridge is not installed; production will run its own check")
        return None
    sys.path.insert(0, bp)
    import bridge  # noqa: E402  (production code, read-only use)
    out = bridge.Out(bad=lambda m: print(f"  ✗ {m}"), note=lambda m: print(f"  ! {m}"),
                     good=lambda m: print(f"  ✓ {m}"))
    bridge.check_plan(json.loads(json.dumps(plan)), out)
    return out.problems


# A value only a real input can give: null in a draft or a dry run, never invented.
# Schema errors at these paths are missing inputs (`ready`), not contract errors.
INPUT_PATHS = [r"^assets/\d+/(path|sha256|permission_ref|paired_input_ref.*)$", r"^hero_strings/[^/]+$",
               r"^approved(/.*)?$"]


def _type_ok(v, t):
    return {"object": isinstance(v, dict), "array": isinstance(v, list), "string": isinstance(v, str),
            "number": num(v), "integer": isinstance(v, int) and not isinstance(v, bool),
            "boolean": isinstance(v, bool), "null": v is None}.get(t, True)


def schema_errors(v, sc, path=""):
    """The subset of JSON Schema 2020-12 that plan.schema.json uses, for workspaces
    without the jsonschema package. [(path, message)]."""
    errs = []
    if "anyOf" in sc:
        if all(schema_errors(v, alt, path) for alt in sc["anyOf"]):
            errs.append((path, f"{json.dumps(v)[:60]} matches none of the allowed shapes"))
        return errs
    t = sc.get("type")
    if t and not any(_type_ok(v, x) for x in ([t] if isinstance(t, str) else t)):
        return [(path, f"{json.dumps(v)[:60]} is not {t}")]
    if "const" in sc and v != sc["const"]:
        errs.append((path, f"{v!r} is not {sc['const']!r}"))
    if "enum" in sc and v not in sc["enum"]:
        errs.append((path, f"{v!r} is not one of {sc['enum']}"))
    if isinstance(v, str):
        if "pattern" in sc and not re.search(sc["pattern"], v):
            errs.append((path, f"{v!r} does not match {sc['pattern']}"))
        if len(v) < sc.get("minLength", 0):
            errs.append((path, "too short"))
    if num(v):
        if "minimum" in sc and v < sc["minimum"]:
            errs.append((path, f"{v} < {sc['minimum']}"))
        if "maximum" in sc and v > sc["maximum"]:
            errs.append((path, f"{v} > {sc['maximum']}"))
        if "exclusiveMinimum" in sc and v <= sc["exclusiveMinimum"]:
            errs.append((path, f"{v} <= {sc['exclusiveMinimum']}"))
    if isinstance(v, dict):
        for k in sc.get("required", []):
            if k not in v:
                errs.append((f"{path}/{k}".lstrip("/"), "is required"))
        props = sc.get("properties", {})
        for k, x in v.items():
            sub = f"{path}/{k}".lstrip("/")
            if k in props:
                errs += schema_errors(x, props[k], sub)
            elif isinstance(sc.get("additionalProperties"), dict):
                errs += schema_errors(x, sc["additionalProperties"], sub)
            elif sc.get("additionalProperties") is False:
                errs.append((sub, "is not allowed"))
    if isinstance(v, list):
        if len(v) < sc.get("minItems", 0) or len(v) > sc.get("maxItems", 10 ** 9):
            errs.append((path, f"{len(v)} items"))
        if isinstance(sc.get("items"), dict):
            for i, x in enumerate(v):
                errs += schema_errors(x, sc["items"], f"{path}/{i}".lstrip("/"))
    return errs


def schema_check(plan, out):
    """plan.schema.json, when production ships it. A draft has no `approved` yet; it is
    checked as if approved, and the null inputs are listed, not failed."""
    if not os.path.exists(SCHEMA):
        out.note("docs/character/plan.schema.json is not in this workspace; the contract above stands in")
        return []
    body = dict(plan)
    body.setdefault("approved", {"words": "(not yet)", "date": "(not yet)"})
    errs = schema_errors(body, load(SCHEMA))
    inputs = [(p, m) for p, m in errs if any(re.match(x, p) for x in INPUT_PATHS)]
    for p, m in errs:
        if (p, m) not in inputs:
            out.no(f"schema: {p or '(root)'}: {m}")
    for p, m in inputs:
        out.note(f"schema, missing input: {p}: {m}")
    if len(inputs) == len(errs):
        out.ok("plan.schema.json: valid" + (f" except {len(inputs)} missing input(s)" if inputs else ""))
    return inputs


# ------------------------------------------------------------------------------ review
def fmt_t(s, e):
    return f"{s:g}–{e:g} s"


def write_review(draft_path):
    plan = load(draft_path)
    brief, _ = brief_of(draft_path)
    out = Out(quiet=True)
    check_contract(plan, out, brief)
    block, dep = readiness(plan, draft_path)
    ed = plan.get("editorial") or {}
    lines = {l["id"]: l for l in plan.get("script") or []}
    beat_of = {lid: b["id"] for b in plan.get("beats") or [] for lid in b.get("lines") or []}
    assets = {a["id"]: a for a in plan.get("assets") or []}
    R = []
    w = R.append
    w(f"# Review — `{plan.get('video_id')}`, revision {plan.get('revision')}")
    w("")
    w(f"`{plan.get('handle')}` · {plan.get('app')} · {plan['format']['length_s']:g} s · 9:16 · "
      f"app insertion {'on' if plan.get('app_insertion') else 'off'}")
    w("")
    w(f"**Content digest:** `{digest(plan)}`")
    w("")
    w("Approve this exact revision with your own words. Any change to the words, actions, timing, "
      "cast, sources, layout or overlays makes a new revision and a new review.")
    w("")
    if brief:
        sr = brief.get("strategy_ref") or {}
        w("## The idea")
        w("")
        w(f"- **Source row:** {sr.get('file')} — {sr.get('section')} — {sr.get('row')} (disposition: {sr.get('disposition')})")
        w(f"- **Idea:** {brief.get('idea')}")
        w(f"- **Viewer moment:** {brief.get('viewer_moment')}")
        w(f"- **Objective:** {ed.get('objective')} ({ed.get('distribution')}); metric: {brief.get('metric', '—')}")
        w("")
        w("## Slots chosen")
        w("")
        w("| Slot | Value | Status | Source | Reason |")
        w("|---|---|---|---|---|")
        for c in brief.get("choices") or []:
            w(f"| {c.get('slot')} | {c.get('value')} | {c.get('status')} | {', '.join(c.get('source_ids') or []) or '—'} | {c.get('reason')} |")
        w("")
        w("## The hook")
        w("")
        h = ed.get("hook") or {}
        w(f"Job `{h.get('job_id')}`, channel `{h.get('channel')}`, framing {', '.join(h.get('framing') or []) or 'none'}. "
          f"Fill: " + "; ".join(f"{k} = “{v}”" for k, v in ((brief.get('anatomy') or {}).get('hook', {}).get('fill') or {}).items()))
        w("")
        for a in brief.get("hook_alternatives") or []:
            mark = "**selected**" if a.get("id") == brief.get("selected_hook") else "alternative"
            w(f"- {mark} `{a.get('id')}`: “{a.get('text')}” ({a.get('channel')}) — {a.get('note', '')}")
        w("")
    ref = plan.get("reference")
    rdg = load(os.path.join(ROOT, ref["reading"])) if isinstance(ref, dict) and ref.get("reading") \
        and os.path.exists(os.path.join(ROOT, ref["reading"])) else None
    if rdg:
        mode = {"close": "a close copy: the beat times, the cuts and the pace are pinned",
                "structure": "the structure only: the hook job, the recipe and the beat order"}.get(ref.get("mode"), ref.get("mode"))
        src = rdg.get("source") or {}
        c = rdg.get("classification") or {}
        w("## The reference")
        w("")
        w(f"`{rdg.get('key')}` by {src.get('handle') or '—'} ({src.get('url') or src.get('post_dir') or src.get('video')}), "
          f"{fmt_t(*(src.get('range_s') or [0, 0]))}; {mode}. Hook job `{(c.get('hook') or {}).get('job_id')}`, recipe "
          f"`{c.get('recipe_id')}`" + (" (a local candidate: this video is an experiment)" if c.get("fit") == "local_candidate" else "") + ".")
        w("")
        w("| # | The reference | Its words | This plan | Our words |")
        w("|---|---|---|---|---|")
        pb = plan.get("beats") or []
        rb = c.get("beats") or []
        for i in range(max(len(pb), len(rb))):
            r = rb[i] if i < len(rb) else {}
            p = pb[i] if i < len(pb) else {}
            ours = " ".join(lines[l]["line"] for l in p.get("lines") or [] if l in lines)
            w(f"| {i + 1} | {r.get('role', '—')} {fmt_t(r['start_s'], r['end_s']) if r else ''} | {r.get('words') or '—'} "
              f"| {p.get('role', '—')} {fmt_t(p['start_s'], p['end_s']) if p.get('start_s') is not None else ''} | {ours or '—'} |")
        w("")
        sp = ((rdg.get("measured") or {}).get("speech") or {})
        if sp.get("wpm"):
            w(f"The reference speaks at {sp['wpm']:g} wpm, longest pause {sp.get('longest_pause_s', '—')} s. "
              "The reference's words are shown beside ours; keeping them verbatim is the user's choice.")
            w("")
    w("## The words")
    w("")
    w("| Line | Beat | Speaker | Words | Delivery |")
    w("|---|---|---|---|---|")
    for lid, l in lines.items():
        w(f"| {lid} | {beat_of.get(lid, '—')} | {l.get('speaker')} | {l.get('line')} | {l.get('delivery', '')} |")
    if not lines:
        w("| — | — | — | no spoken words | — |")
    w("")
    rx_beats = [b for b in reaction_beats(plan) if b.get("reaction")]
    refs = {r.get("id"): r for r in plan.get("reaction_refs") or []}
    if reaction_beats(plan):
        w("## The reaction")
        w("")
        if not rx_beats:
            w("**No reference reaction yet.** The plan is blocked until video-plan picks a real one. "
              "No performance is written without it.")
            w("")
        for b in rx_beats:
            rx = b["reaction"]
            r = refs.get(rx.get("ref_id")) or {}
            w(f"Beat {b.get('id')} ({fmt_t(b['start_s'], b['end_s'])}) performs reference `{r.get('id')}`: post "
              f"`{r.get('post_id')}` by {r.get('handle')} ({r.get('platform')}), {fmt_t(r.get('start_s', 0), r.get('end_s', 0))} "
              f"of `{r.get('video_path')}`" + (f"; notes `{r.get('notes_ref')}`" if r.get("notes_ref") else "") + ".")
            w("")
            w(f"- Framing: {rx.get('framing')}. Distance to the camera: {rx.get('camera_distance')}."
              + (f" Camera: {rx['camera']}." if rx.get("camera") else ""))
            w("")
            w("| Time | From the reference | Face | Eyes | Head | Hands |")
            w("|---|---|---|---|---|---|")
            for st in rx.get("expression_beats") or []:
                rs = st.get("ref_s") or [0, 0]
                w(f"| {fmt_t(st['start_s'], st['end_s'])} | {fmt_t(rs[0], rs[1])} | {st.get('face')} | {st.get('eyes')} | "
                  f"{st.get('head')} | {st.get('hands') or '—'} |")
            w("")
        for r in refs.values():
            if rx_mode(r) == "motion_copy":
                w(f"**Motion copy** (founder, 2026-10-19): production gives `{r.get('video_path')}`, "
                  f"{fmt_t(r.get('start_s', 0), r.get('end_s', 0))} only, to the video model with the handle's approved "
                  "character in a first frame made from the clip's. The clip gives the motion and the timing; its "
                  "sound is not used, and nothing is said. The steps above are the review checklist."
                  + (f" Burned-in text in the clip: {r['burned_in_text']}." if r.get("burned_in_text") else
                     " The clip has no burned-in text."))
            else:
                w("**Written fallback** (the user's choice after a failed motion take"
                  + (f": {r['written_reason']}" if r.get("written_reason") else "") + "): the reference clip is not "
                  "a generation input; production performs the steps above with the handle's approved character. "
                  "Nothing of the reference creator is copied.")
        w("")
    w("## Beat timeline")
    w("")
    w("| Beat | Role | Time | Performance | Framing / layout | What the viewer sees | App | Subjects, set, sources | Facts |")
    w("|---|---|---|---|---|---|---|---|---|")
    for b in plan.get("beats") or []:
        app = "—"
        if b.get("app_on_screen"):
            ds = b.get("demo_source") or "from the library"
            app = f"`{b.get('screen_id')}` ({ds.replace('_', ' ')}), viewer must {b.get('viewer_must')}"
        bind = ", ".join(filter(None, [", ".join(b.get("subject_ids") or []), b.get("set_id") or "",
                                       ", ".join(b.get("source_asset_ids") or [])])) or "—"
        w(f"| {b.get('id')} | {b.get('role')} | {fmt_t(b['start_s'], b['end_s'])} | {b.get('performance')} | "
          f"{b.get('framing')} / {b.get('layout')} | {b.get('action')} | {app} | {bind} | {', '.join(b.get('fact_refs') or []) or '—'} |")
    w("")
    app_bs = [b for b in plan.get("beats") or [] if b.get("app_on_screen")]
    if app_bs:
        w("## The app demo")
        w("")
        for b in app_bs:
            ds = b.get("demo_source")
            if ds == "motion_design":
                st = b.get("screen_story") or {}
                framed = demo is not None and demo.layout_of(plan, b) == "phone_frame"
                where = ("rendered as the bare phone screen and shown inside a phone frame in the lower part of the "
                         "frame, with free space above it where the hook text stays up (demo_layout phone_frame"
                         + ("" if b.get("demo_layout") else ", the default after a reaction hook") + ")" if framed else
                         "rendered full screen at 1080x1920. It fills the frame and looks more like a promotion than "
                         "a hand holding a phone" if b.get("framing") == "app_screen" else
                         "rendered as the bare phone screen and laid into the phone or the panel like a recording. A "
                         "drawn screen in a filmed hand can look pasted on: check the composite closely")
                w(f"Beat {b.get('id')} ({fmt_t(b['start_s'], b['end_s'])}), screen `{b.get('screen_id')}`: **motion design**. "
                  f"The app's real screens rebuilt in code and animated, {where} "
                  "(`scripts/character/motion_design.py`; no video model, no recording). "
                  f"Why not a real recording: {b.get('demo_source_reason')}")
                w("")
                w(f"- Screens (PRODUCT-SCREENS.md): {', '.join(st.get('screens') or []) or '—'}. Rebuilt from: "
                  f"{'; '.join(st.get('rebuilt_from') or []) or '—'}. Fit: {st.get('fit') or 'pad'}.")
                w("")
                w("| At | Screen | Action | Target | The screen shows, word for word |")
                w("|---|---|---|---|---|")
                for x in st.get("steps") or []:
                    at = x.get("at_s")
                    w(f"| {at:g} s | {x.get('screen')} | {x.get('action')} | {x.get('target') or '—'} | "
                      f"{' / '.join(x.get('shows') or [])} |" if num(at) else
                      f"| ? | {x.get('screen')} | {x.get('action')} | {x.get('target') or '—'} | {' / '.join(x.get('shows') or [])} |")
            else:
                w(f"Beat {b.get('id')} ({fmt_t(b['start_s'], b['end_s'])}), screen `{b.get('screen_id')}`: "
                  f"**{(ds or 'from the screen library').replace('_', ' ')}**, the real app"
                  + (f" ({b.get('demo_source_reason')})" if b.get("demo_source_reason") else "") + ".")
            w("")
    w("## Overlays")
    w("")
    if plan.get("overlays"):
        w("| Id | Role | Time | Placement | Exact text |")
        w("|---|---|---|---|---|")
        for o in plan["overlays"]:
            w(f"| {o.get('id')} | {o.get('role')} | {fmt_t(o['start_s'], o['end_s'])} | {o.get('placement')} | {o.get('text')} |")
    else:
        w("None. The spoken words are captioned at assembly.")
    w("")
    w("## The app and its name")
    w("")
    pr = ed.get("product") or {}
    app_t = [fmt_t(b["start_s"], b["end_s"]) for b in plan.get("beats") or [] if b.get("app_on_screen")]
    w(f"- Role `{pr.get('role')}`, presence `{ed.get('app_presence')}`, timing `{pr.get('timing')}` "
      f"({', '.join(app_t) or 'not on screen'}).")
    w(f"- Name said {pr.get('speech_count', 0)} time(s); name locations: {', '.join(pr.get('name_locations') or []) or 'none'}.")
    for sid, hstr in (plan.get("hero_strings") or {}).items():
        w(f"- Screen `{sid}`: hero string {('“' + hstr + '”') if hstr else '**not yet known** (from the real screen)'}.")
    w(f"- Proof `{(ed.get('proof') or {}).get('kind')}`; close `{ed.get('close')}`.")
    w("")
    w("## Cast, world, narrators and sources")
    w("")
    w(f"- Cast `{ed.get('cast_kind')}`: {', '.join(plan.get('characters') or []) or 'no generated character'}; "
      f"set {plan.get('set') or '—'}; outfit {plan.get('outfit') or '—'}.")
    for n in plan.get("narrators") or []:
        w(f"- Narrator `{n.get('id')}`: {n.get('kind')} {n.get('character_ref') or n.get('voice_ref') or n.get('source_ref') or ''}")
    if not plan.get("narrators"):
        w("- No narrator beyond the on-camera character.")
    for aid, a in assets.items():
        state = "on disk" if a.get("path") and os.path.exists(os.path.join(ROOT, a["path"])) else "**missing**"
        w(f"- Asset `{aid}`: {a.get('kind')}, {a.get('origin')}, {a.get('path') or 'no file yet'} — {state}"
          + (f"; trim {a['trim_s']}" if a.get("trim_s") else ""))
    w(f"- Series: {ed.get('series') if isinstance(ed.get('series'), str) else json.dumps(ed.get('series'))}; "
      f"experiment: {(ed.get('experiment') or {}).get('axis')}"
      + (f" against {(ed.get('experiment') or {}).get('base_video_id')}" if (ed.get('experiment') or {}).get('base_video_id') else ""))
    w("")
    pn = plan.get("publishing_note")
    if pn:
        w("## Publishing note (outside the file)")
        w("")
        for k, v in pn.items():
            w(f"- {k}: {v}")
        w("")
    if brief:
        w("## Facts and sources")
        w("")
        for f in brief.get("facts") or []:
            w(f"- `{f.get('id')}` {f.get('claim')} — {f.get('source')} ({'verified' if f.get('verified') else '**not verified**'})")
        for s in brief.get("limitations") or []:
            w(f"- Limitation: {s}")
        w("")
    w("## What is still needed")
    w("")
    if brief and brief.get("missing_inputs"):
        w("| Input | Owner | Blocks |")
        w("|---|---|---|")
        for m in brief["missing_inputs"]:
            w(f"| {m.get('what')} | {m.get('owner')} | {m.get('blocks', '—')} |")
        w("")
    w(f"**Blocking the lock ({len(block)}):**" + ("" if block else " none."))
    for x in block:
        w(f"- {x}")
    w("")
    w(f"**Dependencies for production ({len(dep)}):**" + ("" if dep else " none."))
    for x in dep:
        w(f"- {x}")
    w("")
    w("## Checks")
    w("")
    w(f"Planning contract: {'pass' if not out.bad else f'{len(out.bad)} problem(s)'}.")
    for x in out.bad:
        w(f"- ✗ {x}")
    for x in out.notes:
        w(f"- ! {x}")
    w("")
    p = os.path.join(os.path.dirname(os.path.abspath(draft_path)), "REVIEW.md")
    with open(p, "w") as f:
        f.write("\n".join(R))
    print(f"wrote {os.path.relpath(p, ROOT)} (revision {plan.get('revision')}, digest {digest(plan)[:12]}…)")
    write_ready(draft_path, plan, block, dep)
    return p


def write_ready(plan_path, plan, block, dep):
    """ready.json beside the plan file: the lists `ready` prints, for this revision's digest. The
    Atlas shows them at stage 2 and keeps Approve plan closed while a blocking input is listed."""
    p = os.path.join(os.path.dirname(os.path.abspath(plan_path)), "ready.json")
    with open(p, "w") as f:
        json.dump({"revision": plan.get("revision"), "digest": digest(plan), "blocking": block,
                   "dependencies": dep, "plan": os.path.basename(plan_path)}, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return p


# -------------------------------------------------------------------------------- lock
def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pin(draft_path):
    plan = load(draft_path)
    n = 0
    for obj, key, sha in [(a, "path", "sha256") for a in plan.get("assets") or []] + \
                         [(r, "video_path", "video_sha256") for r in plan.get("reaction_refs") or []]:
        p = os.path.join(ROOT, obj[key]) if obj.get(key) else None
        if p and os.path.exists(p):
            h = sha256_file(p)
            lib_sha = ((library().get(obj.get("library_id") or "") or {}).get("source") or {}).get("video_sha256")
            if lib_sha and lib_sha != h:
                print(f"  ! {obj.get('id')}: {obj[key]} is not the file of library entry {obj['library_id']} "
                      f"(sha256 {h[:12]}… against {lib_sha[:12]}…): check the range again")
            if obj.get(sha) != h:
                obj[sha] = h
                n += 1
    ref = plan.get("reference")
    if isinstance(ref, dict) and ref.get("reading") and os.path.exists(os.path.join(ROOT, ref["reading"])):
        h = sha256_file(os.path.join(ROOT, ref["reading"]))
        if ref.get("sha256") != h:
            ref["sha256"] = h
            n += 1
    for r in plan.get("reaction_refs") or []:
        if r.get("generation_input") == "written" and not r.get("written_reason"):
            r["written_reason"] = WRITTEN_DEFAULT
            n += 1
            print(f"  {r.get('id')}: written_reason {WRITTEN_DEFAULT!r} (the written route, chosen with no reason)")
    if n:
        tmp = atomic_write(os.path.abspath(draft_path), plan)
        os.replace(tmp, os.path.abspath(draft_path))
    print(f"{n} checksum(s) or reason(s) written; digest now {digest(plan)[:12]}… (write REVIEW.md again)")


def atomic_write(path, data):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return tmp


def atlas_approval(lines, video_id, revision, want):
    """The user's "Approve plan" click in the Atlas, from the app's decision log: the last plan line
    for this video must be a plan.approve by the user (no actor) for this revision and this digest.
    Returns (words, date, at). The words say what the user did; nobody writes words for them."""
    mine = [e for e in lines if e.get("kind") in ("plan.approve", "plan.sendback")
            and (e.get("data") or {}).get("video") == video_id]
    if not mine:
        sys.exit(f"no Atlas plan decision for {video_id}: the user approves the plan in the Atlas, "
                 "or gives their words here (--digest --words --date)")
    e = mine[-1]
    d = e.get("data") or {}
    if e["kind"] == "plan.sendback":
        sys.exit(f"the last Atlas decision for {video_id} is a send-back ({e.get('at', '')[:16]}): "
                 f"“{e.get('note', '')}”. Rework the draft as a new revision")
    if e.get("actor"):
        sys.exit(f"the Atlas line was written by {e['actor']!r}, not by the user: it is not an approval")
    if d.get("digest") != want or d.get("revision") != revision:
        sys.exit(f"the Atlas approval is for revision {d.get('revision')}, digest {str(d.get('digest'))[:12]}…; "
                 f"the draft is revision {revision}, digest {want[:12]}…. Write REVIEW.md again and ask again")
    words = (e.get("note") or "").strip() or f"Approve plan (clicked in the Atlas on revision {revision})"
    return words, e["at"][:10], e["at"]


def read_log(slug):
    p = os.path.join(ROOT, "apps", slug or "", "production", "log.jsonl")
    out = []
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            try:
                out.append(json.loads(ln))
            except ValueError:
                pass
    return out


def lock(draft_path, want_digest, words_, date, dry_run, from_atlas=False):
    plan = load(draft_path)
    brief, _ = brief_of(draft_path)
    print(f"lock {os.path.relpath(os.path.abspath(draft_path), ROOT)}")
    if "approved" in plan:
        sys.exit("the draft carries 'approved'; the lock writes it")
    got = digest(plan)
    atlas_at = None
    if from_atlas:
        words_, date, atlas_at = atlas_approval(read_log(plan.get("app")), plan.get("video_id"), plan.get("revision"), got)
        want_digest = got
        print(f"  ✓ the user's Atlas approval of {atlas_at[:16]} is for this revision and digest")
    if want_digest != got:
        sys.exit(f"the draft's digest is {got}; the approval is for {want_digest}. The user approves the "
                 "draft they were shown: write REVIEW.md again and show it.")
    out = Out()
    check_contract(plan, out, brief)
    schema_check(plan, out)
    if out.bad:
        sys.exit(f"{len(out.bad)} contract problem(s); nothing written")
    block, dep = readiness(plan, draft_path)
    for x in dep:
        print(f"  ! dependency: {x}")
    if block and not dry_run:
        for x in block:
            print(f"  ✗ blocking: {x}")
        sys.exit(f"{len(block)} blocking input(s); nothing written. A plan is locked with real inputs only.")
    if not dry_run and not (words_ and re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or "")):
        sys.exit("the lock needs the user's words, quoted, and the date YYYY-MM-DD")
    vid = plan["video_id"]
    vd = os.path.join(ROOT, "pipeline", "character", vid)
    cur = os.path.join(vd, "plan.json")
    if os.path.exists(cur):
        old = load(cur)
        if digest(old) != got and (old.get("revision") or 0) >= plan["revision"]:
            sys.exit(f"pipeline/character/{vid}/plan.json is revision {old.get('revision')} with other content: "
                     "a changed plan is a new revision (raise `revision` in the draft, review, approve)")
        if digest(old) != got and any(os.path.exists(os.path.join(vd, x)) for x in ("video.json", "shots")):
            print("  ! production files exist for the old revision; they are stale and production re-checks them")
    approved = {"words": None if dry_run else words_, "date": None if dry_run else date}
    final = dict(plan)
    final["approved"] = approved
    bp = os.path.join(ROOT, "scripts", "character", "bridge.py")
    if os.path.exists(bp):
        sys.path.insert(0, os.path.dirname(bp))
        import bridge  # noqa: E402
        if bridge.digest(final) != got:
            sys.exit("the bridge computes another digest for this plan; report it, nothing written")
    tv, cd = catalogue(plan.get("app"))
    pa = {"video_id": vid, "revision": plan["revision"], "content_sha256": got,
          "words": approved["words"], "date": approved["date"], "evidence_snapshot_digest": cd}
    if dry_run:
        pa["dry_run"] = True
    if atlas_at:
        pa["approved_in"] = {"atlas_line_at": atlas_at}
    t1 = atomic_write(os.path.join(vd, "planning-approval.json"), pa)
    t2 = atomic_write(cur, final)
    os.replace(t1, os.path.join(vd, "planning-approval.json"))
    os.replace(t2, cur)
    print(f"  ✓ wrote pipeline/character/{vid}/plan.json and planning-approval.json, revision {plan['revision']}, "
          f"digest {got[:12]}…" + (" — DRY RUN, not approved: production refuses it" if dry_run else ""))
    if block:
        print(f"  ! {len(block)} input(s) still missing; see REVIEW.md")
    print("  stop: planning ends here. Production starts with character-shots when its inputs exist.")


# --------------------------------------------------------------------------- reactions
RX_WORDS = re.compile(r"react|shock|surpris|disbelief|gasp|amaz|stunned|jaw|hand to (?:her |his )?(?:mouth|face)", re.I)
VIDEO_EXT = (".mp4", ".mov", ".webm")


def reactions(slug, grep=None, limit=30, job=None):
    """The reaction library first: kept entries, then proposed ones, with the hook job's tags
    first when --job names it. Then the downloaded posts in the workspace's research whose
    notes describe a reaction and that are not in the library. The reference of a reaction
    hook is chosen from these; never from memory."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import reactions as rx
    lib = {"entries": library()}
    entries = [e for e in rx.ranked(lib, job=job)
               if not grep or re.search(grep, json.dumps(e, ensure_ascii=False), re.I)]
    print(f"{len(entries)} library entr{'y' if len(entries) == 1 else 'ies'} (library/reactions/reactions.json)"
          + (f" for hook job {job}" if job else "") + (f", matching {grep!r}" if grep else ""))
    for e in entries[:limit]:
        print(f"- {e['id']} · {e['status']} · {e['length_s']:g} s · {', '.join(e.get('tags') or []) or 'no tags'}"
              f"\n    {e['source']['video']} {e['start_s']:g}–{e['end_s']:g} s · "
              f"{len(e.get('expression_beats') or [])} beat(s)" + (f" · note: {e['note']}" if e.get("note") else ""))
    in_lib = {e["source"].get("post_dir") for e in lib["entries"].values()}
    print()
    roots = [os.path.join(ROOT, "research", slug), os.path.join(ROOT, "apps", slug, "niche", "batches")]
    rows = []
    for top in roots:
        for d, _, files in os.walk(top):
            if "notes.md" not in files:
                continue
            vids = [f for f in files if f.lower().endswith(VIDEO_EXT)]
            if not vids or os.path.relpath(d, ROOT) in in_lib:
                continue
            text = open(os.path.join(d, "notes.md"), errors="replace").read()
            hits = [ln.strip() for ln in text.splitlines() if RX_WORDS.search(ln)]
            if not hits or (grep and not re.search(grep, text, re.I)):
                continue
            m = re.search(r"(\d[\d,]*)\s+views|views\D{0,3}(\d[\d,]*)", text, re.I)
            views = int((m.group(1) or m.group(2)).replace(",", "")) if m else -1
            rows.append((views, os.path.relpath(d, ROOT), vids[0], hits[0][:180]))
    rows.sort(reverse=True)
    print(f"{len(rows)} downloaded post(s) with a reaction in their notes, not in the library"
          + (f", matching {grep!r}" if grep else "") + "; read the notes and the frames before you pick one, "
          "and add the one you use (reactions.py add)")
    for views, d, v, hit in rows[:limit]:
        print(f"- {d}/{v} · views {views if views >= 0 else '?'}\n    {hit}")


# -------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["catalogue", "reactions", "brief", "check", "review", "ready", "pin", "digest", "lock"])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--digest")
    ap.add_argument("--words")
    ap.add_argument("--date")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--grep")
    ap.add_argument("--job")
    ap.add_argument("--from-atlas", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.cmd == "reactions":
        if not a.path:
            sys.exit("reactions <slug>")
        reactions(a.path, a.grep, job=a.job)
        return
    if a.cmd == "catalogue":
        tv, cd = catalogue(a.path)
        print(json.dumps({"taxonomy_version": tv, "catalogue_digest": cd}))
        return
    if not a.path:
        sys.exit("a file path is needed")
    if a.cmd == "digest":
        print(digest(load(a.path)))
        return
    if a.cmd == "review":
        write_review(a.path)
        return
    if a.cmd == "pin":
        pin(a.path)
        return
    if a.cmd == "lock":
        if not a.digest and not a.from_atlas:
            sys.exit("--digest: the digest printed in the REVIEW.md the user approved (or --from-atlas)")
        if a.from_atlas and (a.dry_run or a.words):
            sys.exit("--from-atlas takes the approval from the Atlas line; no --words, no --dry-run")
        lock(a.path, a.digest, a.words, a.date, a.dry_run, a.from_atlas)
        return
    out = Out()
    if a.cmd == "brief":
        print(f"brief {a.path}")
        check_brief(load(a.path), out)
    elif a.cmd == "check":
        print(f"plan contract {a.path}")
        brief, _ = brief_of(a.path)
        plan = load(a.path)
        check_contract(plan, out, brief)
        schema_check(plan, out)
    elif a.cmd == "ready":
        plan = load(a.path)
        block, dep = readiness(plan, a.path)
        print(f"blocking the lock ({len(block)})")
        for x in block:
            print(f"  ✗ {x}")
        print(f"dependencies for production ({len(dep)})")
        for x in dep:
            print(f"  ! {x}")
        if a.json:
            print(f"wrote {os.path.relpath(write_ready(a.path, plan, block, dep), ROOT)}")
        print("the production bridge's check")
        bridge_check(plan)
        print()
        print("ready to lock" if not block else f"{len(block)} blocking input(s)")
        sys.exit(1 if block else 0)
    print()
    if out.bad:
        print(f"{len(out.bad)} problem(s).")
        sys.exit(1)
    print("ok" + (f", {len(out.notes)} note(s)" if out.notes else ""))


if __name__ == "__main__":
    main()
