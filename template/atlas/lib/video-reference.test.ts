/**
 * A recreation video in the studio (REFERENCE-INTO-RECIPES-PLAN.md § 4.1 and § 4.5): the
 * Reference stage read from fixture reading folders (no reading, a reading without its
 * check, a check of another reading.json, a failed check, a good one), the brief's reading
 * path over the row's key, what /media serves of a reading, and a plan row that names
 * originate now kept as a planned video by the build. A temporary workspace (ATLAS_ROOT)
 * and working directory hold every file.
 */

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const WS = mkdtempSync(join(tmpdir(), "atlas-vref-ws-"));
const CWD = mkdtempSync(join(tmpdir(), "atlas-vref-cwd-"));
process.env.ATLAS_ROOT = WS;

const { readReference, readingOf, referenceState } = await import("./video-reference.ts");
const { videoStages } = await import("./video-stages.ts");
const { referenceStatus } = await import("./plain-words.ts");
const { served } = await import("./media-paths.ts");

const SLUG = "pawly";
const KEY = "tiktok-7512345678";
const DIR = `apps/${SLUG}/niche/video/readings/${KEY}`;
const w = (p: string, body: unknown) => {
  const abs = join(WS, p);
  mkdirSync(dirname(abs), { recursive: true });
  writeFileSync(abs, typeof body === "string" ? body : JSON.stringify(body));
};
const sha = (p: string) => createHash("sha256").update(readFileSync(join(WS, p))).digest("hex");
const reset = () => rmSync(join(WS, "apps"), { recursive: true, force: true });
const idea = (extra = {}) => ({ recreate: "close" as const, reference: { key: KEY, reason: null }, ...extra });

const READING = {
  reading_version: 1, key: KEY, app: SLUG,
  source: { origin: "research", platform: "tiktok", post_id: "7512345678", handle: "@y", url: "https://www.tiktok.com/@y/video/7512345678", range_s: [0, 12.4], views: 88410 },
  measured: { duration_s: 12.4, fps: 30, resolution: "1080x1920", cuts: [{ t: 2.1, band: "hard", kept: true }],
    shots: [{ id: "s1", start_s: 0, end_s: 2.1, framing: "face", camera: "push_in", subject: "a woman", action: "looks up" }],
    speech: { wpm: 229, articulation_wpm: 244, silence_pct: 6, longest_pause_s: 0.5 },
    overlays: [{ start_s: 0, end_s: 2.1, text: "nobody told me", position: "top" }] },
  classification: { lane: "discovery", filming_format: "hook_to_demo", hook: { job_id: "discovery_regret", channel: "spoken", fill: {}, spoken_verbatim: "I wish I knew" },
    recipe_id: null, fit: "local_candidate", local_candidate: { id: `local:${SLUG}:fast-cut`, definition: "d", why_no_recipe_fits: "w" },
    beats: [{ role: "attention", start_s: 0, end_s: 2.1, shot_ids: ["s1"], words: "I wish I knew", action: "looks up", product_seen: false }], product: { role: "demo", timing: "late" }, conflicts: [] },
  limits: { length_s: 12.4, pace: { wpm: 229, longest_pause_s: 0.5 }, cut_tolerance_s: 0.25, pace_tolerance: 0.15 },
  limitations: ["one take only"],
};

test("the Reference stage: n/a without Recreate, blocked with no key, then the reading, its check, and done", () => {
  reset();
  assert.equal(readReference(SLUG, { recreate: null, reference: null }), null);
  assert.equal(referenceState({ recreate: null, key: null, readingSha: null, check: null }).state, "n/a");

  const blocked = readReference(SLUG, idea({ reference: { key: null, reason: "the Source cell is empty" } }))!;
  assert.equal(blocked.state, "blocked");
  assert.match(blocked.words, /the Source cell is empty/);

  /* No reading: the agent reads the reference. */
  let r = readReference(SLUG, idea())!;
  assert.deepEqual([r.state, r.words], ["agent", "the agent reads the reference: reference-read"]);
  assert.equal(r.video, null);

  /* A reading and its files, no check yet. */
  w(`${DIR}/reading.json`, READING);
  w(`${DIR}/seg.mp4`, "mp4");
  w(`${DIR}/sheets/sheet_01.png`, "png");
  w(`${DIR}/sheets/sheet_02.png`, "png");
  w(`${DIR}/cuts-hard.txt`, "2.1\n\n6.40\n");
  w(`${DIR}/cuts-probable.txt`, "9.0\nnot a time\n");
  w(`${DIR}/transcript.txt`, "I wish I knew");
  w(`${DIR}/analysis.md`, "# Report");
  r = readReference(SLUG, idea())!;
  assert.equal(r.state, "agent");
  assert.match(r.words, /^the reading is being checked/);
  assert.deepEqual(r.cuts, { hard: [2.1, 6.4], probable: [9], candidate: [] });
  assert.equal(r.sheets.length, 2);
  assert.match(r.video!, new RegExp(`^/media/apps/${SLUG}/niche/video/readings/${KEY}/seg\\.mp4\\?v=`));
  assert.equal(r.transcript, "I wish I knew");
  assert.equal(r.breakdown, null);
  assert.equal(r.reading!.classification.hook!.job, "discovery_regret");
  assert.equal(r.reading!.measured.shots[0].camera, "push_in");

  /* A check of another reading.json: still being checked. */
  w(`${DIR}/reading.check.json`, { ok: true, sha256: "0".repeat(64), problems: [], notes: [], ts: "2026-10-29T10:00:00Z" });
  r = readReference(SLUG, idea())!;
  assert.equal(r.state, "agent");
  assert.match(r.words, /changed after the last check/);
  assert.equal(r.check!.current, false);

  /* A failed check of this reading: still the agent's. */
  w(`${DIR}/reading.check.json`, { ok: false, sha256: sha(`${DIR}/reading.json`), problems: ["beat b2 has no time"] });
  r = readReference(SLUG, idea())!;
  assert.equal(r.state, "agent");
  assert.match(r.words, /1 problem \(beat b2 has no time\)/);

  /* A good check of the file on disk: done. */
  w(`${DIR}/reading.check.json`, { ok: true, sha256: sha(`${DIR}/reading.json`), problems: [], notes: ["fine"] });
  r = readReference(SLUG, idea())!;
  assert.deepEqual([r.state, r.check!.ok, r.check!.current], ["done", true, true]);
  /* reading.json edited after the check: back to the agent. */
  w(`${DIR}/reading.json`, { ...READING, limitations: [] });
  assert.equal(readReference(SLUG, idea())!.state, "agent");
});

test("the brief's source.reading wins over the row's key; a path outside the readings folder does not", () => {
  reset();
  const other = "instagram-C9xYz";
  w(`apps/${SLUG}/niche/video/readings/${other}/reading.json`, { key: other });
  let r = readReference(SLUG, idea(), { source: { kind: "reading", reading: `apps/${SLUG}/niche/video/readings/${other}/reading.json` } })!;
  assert.deepEqual([r.key, r.from], [other, "brief"]);
  r = readReference(SLUG, idea(), { source: { reading: "research/x/reading.json" } })!;
  assert.deepEqual([r.key, r.from], [KEY, "row"]);
  r = readReference(SLUG, idea(), { source: { reading: `apps/other/niche/video/readings/${other}/reading.json` } })!;
  assert.equal(r.key, KEY);  /* A supplied file's reading (file-<sha256 first 12>, read.sh) is read like a post's. */
  const file = "file-a4dafa7de815";
  w(`apps/${SLUG}/niche/video/readings/${file}/reading.json`, { key: file });
  r = readReference(SLUG, idea(), { source: { kind: "reading", reading: `apps/${SLUG}/niche/video/readings/${file}/reading.json` } })!;
  assert.deepEqual([r.key, r.from, r.dir], [file, "brief", `apps/${SLUG}/niche/video/readings/${file}`]);
});

test("reading.json: every field optional, a broken one never crashes", () => {
  assert.equal(readingOf(null), null);
  assert.equal(readingOf([1, 2]), null);
  const r = readingOf({ measured: { cuts: [null, { t: "x" }, { t: 1 }], shots: "no" }, classification: { beats: [{}], hook: 3 } })!;
  assert.deepEqual(r.measured.cuts, [{ t: 1, band: null, kept: null }]);
  assert.deepEqual(r.measured.shots, []);
  assert.equal(r.classification.hook, null);
  assert.equal(r.classification.beats[0].start, null);
  assert.equal(r.source.range, null);
});

test("the stage view: Reference before the plan, never the current stage; its bar in words", () => {
  const base = { id: null, brief: false, draft: null, review: null, lock: null, planPoint: { status: "open" as const, at: null, note: null }, ready: null, production: null, final: null, finalPoint: { status: "open" as const, at: null, note: null }, manual: false };
  assert.equal(videoStages(base).reference, null);
  assert.equal(videoStages({ ...base, reference: { state: "n/a", words: "" } }).reference, null);
  const v = videoStages({ ...base, reference: { state: "agent", words: "the agent reads the reference: reference-read" } });
  assert.deepEqual([v.reference!.n, v.reference!.key, v.current, v.stages[0].key], [0, "reference", 1, "plan"]);
  assert.equal(referenceStatus(v.reference!).text, "The agent reads the reference (reference-read).");
  assert.equal(referenceStatus({ ...v.reference!, state: "done", words: "read and checked" }).text, "The reference is read and checked.");
  assert.equal(referenceStatus({ ...v.reference!, state: "agent", words: "the reading is being checked (reading.py check)" }).text, "The agent checks the reading.");
  assert.equal(referenceStatus({ ...v.reference!, state: "blocked", words: "no reference to read: the Source cell is empty" }).who, "blocked");
});

test("/media serves a reading's seg.mp4 and contact sheets only", () => {
  assert.ok(served(`${DIR}/seg.mp4`));
  assert.ok(served(`${DIR}/sheets/sheet_01.png`));
  for (const no of ["reading.json", "reading.check.json", "transcript.txt", "analysis.md", "breakdown.md", "manifest.json", "cuts-hard.txt", "sheets/sheet_01.jpg", "other.mp4"]) assert.ok(!served(`${DIR}/${no}`), no);
  assert.ok(!served(`apps/${SLUG}/niche/video/readings/youtube-1/seg.mp4`));
  assert.ok(!served(`apps/${SLUG}/niche/video/readings/${KEY}/../x/seg.mp4`));
});

test("the build: a row that names originate is kept as a planned video, with one warning", () => {
  reset();
  w(`apps/${SLUG}/production/PLAN.md`, [
    "# Plan — 2026-10-05 to 2026-10-11", "", "App: Pawly", "",
    "| Day | Date | Handle | Slot | Topic | Format / variation | Arm | Source | Kind | Video type | Recreate |",
    "|---|---|---|---|---|---|---|---|---|---|---|",
    "| 1 | 10-06 | maya | PM | a recreation | originate, stage 5 | arm | `@y`, 88,410, https://www.tiktok.com/@y/video/7512345678 | video | talking_head | close |",
    "| 1 | 10-06 | maya | AM | a slideshow | tip list | arm | `@z`, 1,000 | slideshow | | |",
    "",
  ].join("\n"));
  const out = execFileSync(process.execPath, [join(HERE, "..", "scripts", "build-production.mjs")], { cwd: CWD, env: { ...process.env, ATLAS_ROOT: WS }, encoding: "utf8" });
  assert.match(out, /plan: 1 video row\(s\) name originate: plan them with video-plan/);
  const built = JSON.parse(readFileSync(join(CWD, "data", `production-${SLUG}.json`), "utf8"));
  const row = built.rows.find((r: any) => r.kind === "video");
  assert.ok(row, "the originate row is in the studio");
  assert.equal(row.video.recreate, "close");
  assert.deepEqual(row.video.reference, { key: KEY, reason: null });
  assert.equal(built.rows.length, 2);
});
