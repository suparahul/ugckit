/**
 * The live Atlas: the open pages follow the work as it happens.
 *
 * Two kinds of event go to every open page, through /api/live (server-sent events):
 *
 *   data   something the pages read changed: the page asks the server again
 *          (router.refresh), so new posts and creators appear with no reload.
 *   go     the agent sent the Atlas to a page: `scripts/atlas.sh --open <path>`
 *          writes data/live-open.json ({ path, at }), and every open page goes there.
 *
 * WHERE THE DATA EVENTS COME FROM. The server watches the workspace's sources:
 *
 *   research/                  any write (a search file, a harvested posts.json, a cover,
 *                              a video, HOOKS.md) -> scripts/build-index.mjs, then `data`
 *   research/<p>/searches/,    -> scripts/build-niche.mjs as well (the niche page reads
 *   apps/<slug>/niche/            R1's searches and its own)
 *   pipeline/state/            the ledger, read live by the pages -> build-index, then `data`
 *   apps/                      read live by the pages -> `data`
 *   data/*.json                a built index written by anyone (atlas.sh --index, the
 *                              production build) -> `data`
 *
 * So a script only has to write its files as it goes: no script calls the Atlas.
 * The rebuilds are throttled: the first write starts a timer, every write until it
 * fires rides along, one build runs at a time, and a write during a build runs
 * the build once more after it. A harvest writing hundreds of covers makes one
 * rebuild every few seconds, not hundreds.
 *
 * Started on the first page that listens, once per server process (globalThis
 * holds it, so a second copy of this module does not watch twice).
 */

import { spawn } from "node:child_process";
import { existsSync, readFileSync, watch, type FSWatcher } from "node:fs";
import { join, sep } from "node:path";

import { APPS_DIR, RESEARCH_DIR, ROOT, STATE_FILE } from "./root";

export type LiveEvent = { type: "data"; at: number } | { type: "go"; path: string; at: number };
type Listener = (e: LiveEvent) => void;

const ATLAS = process.cwd();
const DATA = join(ATLAS, "data");
export const OPEN_FILE = join(DATA, "live-open.json");
/** Wait this long after the first write before a rebuild; the writes in between ride along. */
const SETTLE_MS = 1500;
/** The data events to the pages, at most one per this. */
const NOTIFY_MS = 700;

type Builder = "index" | "niche";
const SCRIPT: Record<Builder, string> = { index: "build-index.mjs", niche: "build-niche.mjs" };

type State = {
  listeners: Set<Listener>;
  started: boolean;
  watchers: FSWatcher[];
  dirty: Set<Builder>;
  timer: NodeJS.Timeout | null;
  running: boolean;
  notifyTimer: NodeJS.Timeout | null;
  lastOpen: number;
};

const G = globalThis as unknown as { __ugckitLive?: State };
const S: State = (G.__ugckitLive ??= { listeners: new Set(), started: false, watchers: [], dirty: new Set(), timer: null, running: false, notifyTimer: null, lastOpen: 0 });

export function subscribe(fn: Listener): () => void {
  start();
  S.listeners.add(fn);
  return () => { S.listeners.delete(fn); };
}

function emit(e: LiveEvent) {
  for (const fn of S.listeners) {
    try { fn(e); } catch { /* a closed stream drops out on its own */ }
  }
}

function notifyData() {
  if (S.notifyTimer) return;
  S.notifyTimer = setTimeout(() => { S.notifyTimer = null; emit({ type: "data", at: Date.now() }); }, NOTIFY_MS);
}

/* ------------------------------------------------------------- the open page */

/** The page the agent last sent the Atlas to, when it is new since the last look. */
function readOpen() {
  try {
    const j = JSON.parse(readFileSync(OPEN_FILE, "utf8")) as { path?: unknown; at?: unknown };
    const path = typeof j.path === "string" ? j.path : "";
    const at = Number(j.at) || 0;
    /* Only a path on this server: never another site. */
    if (!path.startsWith("/") || path.startsWith("//") || at <= S.lastOpen) return;
    S.lastOpen = at;
    emit({ type: "go", path, at });
  } catch { /* none yet, or mid-write: the rename that ends the write is seen again */ }
}

/* ------------------------------------------------------------- the rebuilds */

function schedule(b: Builder) {
  S.dirty.add(b);
  if (!S.timer && !S.running) S.timer = setTimeout(runBuilds, SETTLE_MS);
}

async function runBuilds() {
  S.timer = null;
  if (S.running) return;
  S.running = true;
  try {
    while (S.dirty.size) {
      const todo = [...S.dirty];
      S.dirty.clear();
      for (const b of todo) await build(b);
      notifyData();
      /* Writes during the build: let them settle before the next one. */
      if (S.dirty.size) await new Promise((r) => setTimeout(r, SETTLE_MS));
    }
  } finally {
    S.running = false;
  }
}

function build(b: Builder): Promise<void> {
  return new Promise((resolve) => {
    const p = spawn(process.execPath, ["--no-warnings", join("scripts", SCRIPT[b])], { cwd: ATLAS, env: { ...process.env, ATLAS_ROOT: ROOT }, stdio: ["ignore", "ignore", "pipe"] });
    let err = "";
    p.stderr?.on("data", (d) => { if (err.length < 4000) err += String(d); });
    p.on("error", () => resolve());
    p.on("close", (code) => {
      if (code !== 0) console.error(`[live] ${SCRIPT[b]} failed (${code}): ${err.trim().slice(-600)}`);
      resolve();
    });
  });
}

/* ------------------------------------------------------------- the watchers */

/** Files a write makes and unmakes on the way: a temp, a partial download, the index's own logo fetch. */
const NOISE = /(^|[\\/])(\.[^\\/]*|[^\\/]*\.(tmp|part|src|swp)|logo\.jpg)$/;

function onResearch(rel: string) {
  if (NOISE.test(rel)) return;
  schedule("index");
  if (rel.split(sep).includes("searches")) schedule("niche");
}

function onApps(rel: string) {
  if (NOISE.test(rel)) return;
  if (rel.split(sep)[1] === "niche") schedule("niche");
  notifyData();
}

function onData(name: string) {
  if (name === "live-open.json") return readOpen();
  if (name.endsWith(".json") && !NOISE.test(name)) notifyData();
}

/** Watch a folder, or wait for it to exist: a fresh workspace has no research/ yet. */
function watchDir(dir: string, recursive: boolean, fn: (rel: string) => void) {
  const attach = () => {
    try {
      const w = watch(dir, { recursive, persistent: false }, (_ev, name) => fn(name ? String(name) : ""));
      w.on("error", () => { /* the folder went away; the next start watches it again */ });
      S.watchers.push(w);
      return true;
    } catch {
      return false;
    }
  };
  if (existsSync(dir) && attach()) return;
  const t = setInterval(() => { if (existsSync(dir) && attach()) { clearInterval(t); fn(""); } }, 5000);
  t.unref();
}

function start() {
  if (S.started) return;
  S.started = true;
  /* A page sent before this server started is not news. */
  try { S.lastOpen = Number(JSON.parse(readFileSync(OPEN_FILE, "utf8")).at) || 0; } catch { S.lastOpen = 0; }
  watchDir(RESEARCH_DIR, true, onResearch);
  watchDir(APPS_DIR, true, onApps);
  const stateDir = join(STATE_FILE, "..");
  watchDir(stateDir, false, (name) => { if (name === "pipeline.json" || name === "") { schedule("index"); notifyData(); } });
  watchDir(DATA, false, onData);
}
