/**
 * The competitor search, as the home base shows it while it runs (phase 3, R1),
 * and the promoters it finds after (R2). Read live from the ledger and the
 * research folder; nothing here is indexed.
 *
 *   competitorSlots   the five slots of the tracker's competitor card: one per app
 *                     in the ledger, with its icon and store name
 *                     (scripts/app-icon.sh writes research/<p>/<app>/icon.jpg and
 *                     store.json), and whether a search round runs now
 *                     (scripts/apps.sh writes research/<p>/searching.json, with its pid).
 *   promotersFound    every creator R2 found for the confirmed apps, from each
 *                     app's candidates.tsv (scripts/network.sh, its --free run first),
 *                     with the decision the ledger holds for it.
 *
 * The posts the searches found are not shown anywhere: only their creators, here.
 */

import { join } from "node:path";

import { ledgerApps, ledgerProject } from "./ledger";
import { exists, readJson, readText, RESEARCH_DIR } from "./root";

export const SLOTS = 5;

export type Slot = { name: string; label: string; icon: string | null; confirmed: boolean; userNamed: boolean };
export type Competitors = { slots: Slot[]; searching: boolean; keywords: string[]; confirmed: boolean };

const media = (slug: string, app: string, file: string) => `/media/${encodeURIComponent(slug)}/${encodeURIComponent(app)}/${file}`;

function alive(pid: number): boolean {
  try { process.kill(pid, 0); return true; } catch (e) { return (e as NodeJS.ErrnoException).code === "EPERM"; }
}

export function competitorSlots(slug: string): Competitors {
  const apps = ledgerApps(slug);
  const slots: Slot[] = apps.map(({ name, row }) => {
    const dir = join(RESEARCH_DIR, slug, name);
    const store = readJson<{ name?: string }>(join(dir, "store.json"));
    return {
      name,
      label: store?.name || name.replace(/[-_]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
      icon: exists(join(dir, "icon.jpg")) ? media(slug, name, "icon.jpg") : exists(join(dir, "logo.jpg")) ? media(slug, name, "logo.jpg") : null,
      confirmed: row.confirmed === "yes",
      userNamed: /named by the user/i.test(String(row.note ?? "")),
    };
  });
  const run = readJson<{ pid?: number; keywords?: string[] }>(join(RESEARCH_DIR, slug, "searching.json"));
  const searching = !!run?.pid && alive(run.pid);
  return { slots, searching, keywords: searching ? run?.keywords ?? [] : [], confirmed: slots.length > 0 && slots.every((s) => s.confirmed) };
}

export type Promoter = {
  handle: string;
  app: string;
  name: string;
  followers: number | null;
  /** Posts the searches found of this creator. */
  posts: number;
  /** In how many of them the caption or a hashtag names the app. */
  namesApp: number;
  inHandle: boolean;
  inBio: boolean;
  inSound: boolean;
  bestViews: number;
  bestUrl: string;
  profile: string;
  /** found · kept · confirmed · rejected */
  state: "found" | "kept" | "confirmed" | "rejected";
};

const num = (v: string | undefined) => {
  const x = Number(String(v ?? "").replace(/[, ]/g, ""));
  return Number.isFinite(x) && String(v ?? "").trim() !== "" ? x : null;
};

/** Every creator R2 found, one row a handle (the app with the strongest evidence), in the order the files list them. */
export function promotersFound(slug: string): Promoter[] {
  const project = ledgerProject(slug);
  const rejected = new Set(Object.keys(project?.research?.rejected ?? {}));
  const byHandle = new Map<string, Promoter>();
  for (const { name: app, row } of ledgerApps(slug)) {
    const tsv = readText(join(RESEARCH_DIR, slug, app, "candidates.tsv"));
    if (!tsv) continue;
    const [head, ...lines] = tsv.split("\n").filter((l) => l.trim());
    const cols = (head ?? "").split("\t");
    const kept = row.handles ?? {};
    for (const line of lines) {
      const v = line.split("\t");
      const g = (k: string) => v[cols.indexOf(k)];
      const handle = g("handle");
      if (!handle) continue;
      const k = kept[handle] as { checked?: string; harvested?: string } | undefined;
      const p: Promoter = {
        handle, app,
        name: g("name") ?? "",
        followers: num(g("followers")),
        posts: num(g("posts")) ?? 0,
        namesApp: num(g("names_app")) ?? 0,
        inHandle: g("in_handle") === "yes",
        inBio: g("in_bio") === "yes",
        inSound: (num(g("in_sound")) ?? 0) > 0,
        bestViews: num(g("best_views")) ?? 0,
        bestUrl: g("best_url") ?? "",
        profile: g("profile") || `https://www.tiktok.com/@${handle}`,
        state: rejected.has(handle) ? "rejected" : k?.checked === "yes" || k?.harvested === "yes" ? "confirmed" : k ? "kept" : "found",
      };
      const had = byHandle.get(handle);
      const weight = (x: Promoter) => (x.state === "confirmed" ? 3 : x.state === "kept" ? 2 : 0) + (x.namesApp || x.inHandle || x.inBio || x.inSound ? 1 : 0);
      if (!had || weight(p) > weight(had)) byHandle.set(handle, had ? { ...p, posts: Math.max(p.posts, had.posts) } : p);
    }
  }
  return [...byHandle.values()];
}

/** The evidence of a found creator, in a few words. */
export function evidenceOf(p: Promoter): string {
  const e: string[] = [];
  if (p.namesApp) e.push(`names the app in ${p.namesApp} ${p.namesApp === 1 ? "post" : "posts"}`);
  if (p.inHandle) e.push("in the handle");
  if (p.inBio) e.push("in the bio");
  if (p.inSound) e.push("the app’s sound");
  return e.join(" · ") || "no evidence yet";
}
