/**
 * The Reference stage of a recreation video (research/ai-ugc/REFERENCE-INTO-RECIPES-PLAN.md
 * § 4.2 and § 4.5): a plan row with `Recreate` names a reference video, `reference-read`
 * reads it into one folder, read here in place:
 *
 *   apps/<slug>/niche/video/readings/<key>/
 *     seg.mp4                 the trimmed reference (served by /media)
 *     sheets/sheet_NN.png     the contact sheets (served by /media)
 *     manifest.json           ingest's manifest
 *     cuts-hard.txt, cuts-probable.txt, cuts-candidate.txt   one time in seconds per line
 *     transcript.txt, prosody.txt   the Whisper passes and the pace
 *     analysis.md             the watching report
 *     breakdown.md            the agent's reconciliation
 *     reading.json            the reading: the source, the measured shots, the classification
 *     reading.check.json      reading.py check: ok, and the sha256 of the reading.json it checked
 *
 * The key is the row's (lib/video-row.ts referenceKeyOf); once a brief exists, its
 * source.reading (a path to reading.json, relative to the workspace) wins. The stage is
 * done when the check is ok for the reading.json on disk now. It has no decision of its
 * own: the user answers through the plan's Send back. Nothing here writes; every field of
 * reading.json is optional, and a broken file reads as missing, never a crash.
 */

import { createHash } from "node:crypto";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

import { mediaUrl } from "./media-paths.ts";
import { APPS_DIR } from "./root.ts";
import { validReadingKey, type Recreate, type VideoIdea } from "./video-row.ts";
import type { StageState } from "./video-stages.ts";

export type Shot = { id: string; start: number | null; end: number | null; framing: string | null; camera: string | null; subject: string | null; action: string | null };
export type ReadingBeat = { role: string | null; start: number | null; end: number | null; shots: string[]; words: string | null; action: string | null; productSeen: boolean | null };

/** reading.json, every field optional (§ 4.2). */
export type Reading = {
  key: string | null;
  source: { origin: string | null; platform: string | null; postId: string | null; handle: string | null; url: string | null; postDir: string | null; video: string | null; range: [number, number] | null; views: number | null };
  measured: {
    duration: number | null; fps: number | null; resolution: string | null;
    cuts: { t: number; band: string | null; kept: boolean | null }[];
    shots: Shot[];
    speech: { wpm: number | null; articulationWpm: number | null; silencePct: number | null; longestPause: number | null } | null;
    overlays: { start: number | null; end: number | null; text: string; position: string | null }[];
  };
  classification: {
    lane: string | null; filmingFormat: string | null;
    hook: { job: string | null; channel: string | null; spoken: string | null; overlay: string | null } | null;
    recipe: string | null; fit: string | null;
    localCandidate: { id: string | null; definition: string | null; why: string | null } | null;
    beats: ReadingBeat[];
    product: { role: string | null; timing: string | null } | null;
    conflicts: string[];
  };
  limits: { length: number | null; wpm: number | null; longestPause: number | null; cutTolerance: number | null; paceTolerance: number | null } | null;
  limitations: string[];
};

export type ReferenceView = {
  mode: Recreate;
  key: string | null;
  /** Where the key came from: the brief's source.reading, or the plan row's Source. */
  from: "brief" | "row";
  /** The reading folder, relative to the workspace. */
  dir: string | null;
  state: StageState;
  words: string;
  /** The trimmed reference, served from the reading folder. */
  video: string | null;
  reading: Reading | null;
  check: { ok: boolean; current: boolean; problems: string[]; notes: string[]; ts: string | null } | null;
  cuts: { hard: number[]; probable: number[]; candidate: number[] };
  sheets: string[];
  transcript: string | null;
  prosody: string | null;
  analysis: string | null;
  breakdown: string | null;
};

const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
const str = (v: unknown): string | null => (typeof v === "string" && v.trim() ? v : null);
const arr = (v: unknown): any[] => (Array.isArray(v) ? v.filter((x) => x !== null && x !== undefined) : []);
const obj = (v: unknown): any => (v && typeof v === "object" && !Array.isArray(v) ? v : null);
const bool = (v: unknown): boolean | null => (typeof v === "boolean" ? v : null);

/** reading.json as the page reads it: whatever is there, typed; anything malformed is null or empty. */
export function readingOf(j: unknown): Reading | null {
  const r = obj(j);
  if (!r) return null;
  const s = obj(r.source) ?? {};
  const m = obj(r.measured) ?? {};
  const c = obj(r.classification) ?? {};
  const sp = obj(m.speech);
  const h = obj(c.hook);
  const lc = obj(c.local_candidate);
  const pr = obj(c.product);
  const l = obj(r.limits);
  const range = Array.isArray(s.range_s) && num(s.range_s[0]) !== null && num(s.range_s[1]) !== null ? [num(s.range_s[0])!, num(s.range_s[1])!] as [number, number] : null;
  return {
    key: str(r.key),
    source: { origin: str(s.origin), platform: str(s.platform), postId: str(s.post_id) ?? (num(s.post_id) !== null ? String(s.post_id) : null), handle: str(s.handle), url: str(s.url), postDir: str(s.post_dir), video: str(s.video), range, views: num(s.views) },
    measured: {
      duration: num(m.duration_s), fps: num(m.fps), resolution: str(m.resolution),
      cuts: arr(m.cuts).map(obj).filter((x) => x && num(x.t) !== null).map((x) => ({ t: num(x.t)!, band: str(x.band), kept: bool(x.kept) })),
      shots: arr(m.shots).map(obj).filter(Boolean).map((x, i) => ({ id: str(x.id) ?? `s${i + 1}`, start: num(x.start_s), end: num(x.end_s), framing: str(x.framing), camera: str(x.camera), subject: str(x.subject), action: str(x.action) })),
      speech: sp ? { wpm: num(sp.wpm), articulationWpm: num(sp.articulation_wpm), silencePct: num(sp.silence_pct), longestPause: num(sp.longest_pause_s) } : null,
      overlays: arr(m.overlays).map(obj).filter((x) => x && str(x.text)).map((x) => ({ start: num(x.start_s), end: num(x.end_s), text: String(x.text), position: str(x.position) })),
    },
    classification: {
      lane: str(c.lane), filmingFormat: str(c.filming_format),
      hook: h ? { job: str(h.job_id), channel: str(h.channel), spoken: str(h.spoken_verbatim), overlay: str(h.overlay_verbatim) } : null,
      recipe: str(c.recipe_id), fit: str(c.fit),
      localCandidate: lc ? { id: str(lc.id), definition: str(lc.definition), why: str(lc.why_no_recipe_fits) } : null,
      beats: arr(c.beats).map(obj).filter(Boolean).map((x) => ({ role: str(x.role), start: num(x.start_s), end: num(x.end_s), shots: arr(x.shot_ids).map(String), words: str(x.words), action: str(x.action), productSeen: bool(x.product_seen) })),
      product: pr ? { role: str(pr.role), timing: str(pr.timing) } : null,
      conflicts: arr(c.conflicts).map(String),
    },
    limits: l ? { length: num(l.length_s), wpm: num(obj(l.pace)?.wpm), longestPause: num(obj(l.pace)?.longest_pause_s), cutTolerance: num(l.cut_tolerance_s), paceTolerance: num(l.pace_tolerance) } : null,
    limitations: arr(r.limitations).map(String),
  };
}

/**
 * The stage's state from what is on disk (§ 4.5): n/a without Recreate; blocked with no
 * key; the agent's turn while there is no reading, or while the check is missing, failed,
 * or for another reading.json than the one on disk; done when it is ok for this one.
 */
export function referenceState(x: { recreate: Recreate | null; key: string | null; reason?: string | null; readingSha: string | null; check: { ok?: unknown; sha256?: unknown; problems?: unknown } | null }): { state: StageState; words: string } {
  if (!x.recreate) return { state: "n/a", words: "no Recreate in the plan row" };
  if (!x.key) return { state: "blocked", words: `no reference to read: ${x.reason ?? "the plan row names none"}` };
  if (!x.readingSha) return { state: "agent", words: "the agent reads the reference: reference-read" };
  const c = x.check;
  if (!c) return { state: "agent", words: "the reading is being checked (reading.py check)" };
  if (c.sha256 !== x.readingSha) return { state: "agent", words: "the reading is being checked: reading.json changed after the last check" };
  if (c.ok !== true) {
    const p = arr(c.problems).map(String);
    return { state: "agent", words: `the reading is being checked: the last check found ${p.length || "a"} problem${p.length === 1 ? "" : "s"}${p.length ? ` (${p[0]})` : ""}` };
  }
  return { state: "done", words: "read and checked" };
}

const readText = (p: string): string | null => { try { return readFileSync(p, "utf8"); } catch { return null; } };
const readJson = (p: string): any => { try { return JSON.parse(readFileSync(p, "utf8")); } catch { return null; } };
const shaOf = (p: string): string | null => { try { return createHash("sha256").update(readFileSync(p)).digest("hex"); } catch { return null; } };
/** A cut list: one time in seconds per line; blank or unreadable lines are skipped. */
const times = (p: string): number[] => [...new Set((readText(p) ?? "").split("\n").map((l) => l.trim()).filter(Boolean).map((l) => Number(l.split(/[\s,]/)[0])).filter((n) => Number.isFinite(n) && n >= 0))].sort((a, b) => a - b);
const stamp = (p: string): string | null => { try { return Math.round(statSync(p).mtimeMs).toString(36); } catch { return null; } };

/** The key of brief.json's source.reading, when it points into this app's readings folder. */
export function briefReadingKey(slug: string, brief: any): string | null {
  const p = str(obj(obj(brief)?.source)?.reading);
  const m = p?.replace(/^\.\//, "").match(/^apps\/([^/]+)\/niche\/video\/readings\/([^/]+)\/reading\.json$/);
  return m && m[1] === slug && validReadingKey(m[2]) ? m[2] : null;
}

/** The Reference stage of a video row, read from its reading folder; null when the row has no Recreate. */
export function readReference(slug: string, idea: Partial<Pick<VideoIdea, "recreate" | "reference">> | null | undefined, brief: any = null): ReferenceView | null {
  if (!idea?.recreate) return null;
  const fromBrief = briefReadingKey(slug, brief);
  const key = fromBrief ?? (validReadingKey(idea.reference?.key) ? idea.reference!.key : null);
  const base: ReferenceView = { mode: idea.recreate, key, from: fromBrief ? "brief" : "row", dir: null, state: "blocked", words: "", video: null, reading: null, check: null, cuts: { hard: [], probable: [], candidate: [] }, sheets: [], transcript: null, prosody: null, analysis: null, breakdown: null };
  if (!key) return { ...base, ...referenceState({ recreate: idea.recreate, key: null, reason: idea.reference?.reason ?? null, readingSha: null, check: null }) };
  const rel = `apps/${slug}/niche/video/readings/${key}`;
  const dir = join(APPS_DIR, slug, "niche", "video", "readings", key);
  const readingSha = shaOf(join(dir, "reading.json"));
  const checkJ = obj(readJson(join(dir, "reading.check.json")));
  const seg = stamp(join(dir, "seg.mp4"));
  let sheets: string[] = [];
  try { sheets = readdirSync(join(dir, "sheets")).filter((f) => /^[\w-][\w.-]*\.png$/i.test(f)).sort(); } catch { /* no sheets */ }
  return {
    ...base,
    dir: rel,
    ...referenceState({ recreate: idea.recreate, key, readingSha, check: checkJ }),
    video: seg ? mediaUrl(`${rel}/seg.mp4`, seg) : null,
    reading: readingOf(readJson(join(dir, "reading.json"))),
    check: checkJ ? { ok: checkJ.ok === true, current: !!readingSha && checkJ.sha256 === readingSha, problems: arr(checkJ.problems).map(String), notes: arr(checkJ.notes).map(String), ts: str(checkJ.ts) } : null,
    cuts: { hard: times(join(dir, "cuts-hard.txt")), probable: times(join(dir, "cuts-probable.txt")), candidate: times(join(dir, "cuts-candidate.txt")) },
    sheets: sheets.map((f) => mediaUrl(`${rel}/sheets/${f}`, stamp(join(dir, "sheets", f)))).filter((u): u is string => !!u),
    transcript: readText(join(dir, "transcript.txt")),
    prosody: readText(join(dir, "prosody.txt")),
    analysis: readText(join(dir, "analysis.md")),
    breakdown: readText(join(dir, "breakdown.md")),
  };
}
