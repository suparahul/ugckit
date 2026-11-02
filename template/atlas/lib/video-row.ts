/**
 * A video idea in the studio plan: the posts table's `Kind` column and the
 * optional video columns, read by their headers so their order is free and an
 * old plan (no such columns) reads as before.
 *
 *   | … | Source | … | Kind | Video type | Hook | Hook job | Length | Recreate |
 *
 * Kind is `slideshow` (the default, and every row of an old plan) or `video`.
 * Video type is a filming format of the kit's video brain, or `reaction` (its
 * hook channel); Hook job is one of the brain's twelve hook jobs; Length is a
 * length band of the brain, or seconds. The controlled values are read from
 * brain/video-patterns.json, never listed here. A filled optional cell is the
 * user's decision (video-plan keeps it verbatim, status user); an empty one is
 * chosen by video-plan. Recreate is `close` (a close copy: the timing pinned) or
 * `structure` (the structure only) of the reference the row's Source names (a
 * TikTok or Instagram URL, a post folder, or a supplied file); empty means no recreation
 * (REFERENCE-INTO-RECIPES-PLAN.md § 4.1). Used by scripts/build-production.mjs;
 * pure, no fs.
 */

export type Kind = "slideshow" | "video";

export type VideoIdea = {
  /** The brain's filming format, or `reaction`. Null when the cell is empty. */
  type: string | null;
  /** The hook text, verbatim. */
  hook: string | null;
  /** One of the twelve hook jobs. */
  hookJob: string | null;
  /** A length band ("15", "35-60") or seconds ("12"). */
  length: string | null;
  /** Recreate: a close copy of the reference (the timing pinned) or its structure only. Null: no recreation. */
  recreate: Recreate | null;
  /** The reference of a recreation: its reading key (`<platform>-<post_id>`, `file-<sha12>`), or null with the reason. Null without Recreate. */
  reference: { key: string | null; reason: string | null } | null;
};

export type Recreate = "close" | "structure";

export type BrainValues = { videoTypes: string[]; hookJobs: string[]; lengths: string[]; aliases: Record<string, string> };

/** The controlled values of the kit's video brain (the parsed brain/video-patterns.json). */
export function brainValues(patterns: unknown): BrainValues | null {
  const p = patterns as { slots?: Record<string, string[]>; aliases?: { filming_format?: Record<string, string> }; patterns?: { id: string; kind: string }[] } | null;
  if (!p?.slots?.filming_format) return null;
  const channels = p.slots.hook_channel ?? [];
  return {
    videoTypes: [...p.slots.filming_format, ...(channels.includes("reaction") ? ["reaction"] : [])],
    hookJobs: (p.patterns ?? []).filter((x) => x.kind === "hook").map((x) => x.id),
    lengths: p.slots.length_band ?? [],
    aliases: p.aliases?.filming_format ?? {},
  };
}

const HEADS = { kind: /^kind$/i, tags: /^tags$/i, type: /^video type$/i, hook: /^hook$/i, hookJob: /^hook job$/i, length: /^length$/i, recreate: /^recreate$/i, source: /^source\b/i } as const;
export type Columns = Partial<Record<keyof typeof HEADS, number>>;

/** Where each optional column sits, from the table's header cells. */
export function columnsOf(head: string[]): Columns {
  const cols: Columns = {};
  head.forEach((h, i) => {
    const t = h.replace(/[`*]/g, "").trim();
    for (const [k, re] of Object.entries(HEADS)) if (re.test(t) && cols[k as keyof Columns] === undefined) cols[k as keyof Columns] = i;
  });
  return cols;
}

const cell = (c: string[], i: number | undefined): string | null => {
  if (i === undefined) return null;
  const v = (c[i] ?? "").replace(/`/g, "").replace(/\*\*/g, "").trim();
  return v && !/^[—–-]$/.test(v) ? v : null;
};

/** The row's tags (`#a #b`), as written. */
export const tagsOf = (c: string[], cols: Columns): string[] => (cell(c, cols.tags)?.match(/#[\w]+/g) ?? []);

export const kindOf = (c: string[], cols: Columns): Kind => (/^video$/i.test(cell(c, cols.kind) ?? "") ? "video" : "slideshow");

/** An old row that names `originate` (the stage 5 of the recreation path from before): kept as a planned video, with a warning to plan it with video-plan. */
export const namesOriginate = (format: string) => /\boriginate\b/i.test(format);

/** A reading key: `<platform>-<post_id>`, or `file-<sha256 first 12>` for a supplied file (what
 * scripts/reference/read.sh names it), safe as a folder name (apps/<slug>/niche/video/readings/<key>/). */
export const validReadingKey = (k: unknown): k is string => typeof k === "string" && /^((tiktok|instagram)-[A-Za-z0-9_-]{1,64}|file-[0-9a-f]{12})$/.test(k);

/**
 * The reading key of a reference, from the Source cell: `tiktok-<id>` from a TikTok
 * `/video/<id>` URL, `instagram-<shortcode>` from an Instagram `/reel/<code>` or `/p/<code>`
 * URL, `tiktok-<folder>` from a post folder (`research/…` or `apps/<slug>/niche/batches/…`,
 * whose folder names are post ids). A file the user supplied (`apps/<slug>/niche/video/supplied/<file>`,
 * the reference-read skill): `file-<sha256 first 12>` of its content, from `fileSha` (the caller reads
 * the file; this module stays pure). Anything else: no key, and the reason.
 */
export function referenceKeyOf(source: string | null, fileSha?: (rel: string) => string | null): { key: string | null; reason: string | null } {
  const s = (source ?? "").replace(/[`*]/g, " ");
  const no = (reason: string) => ({ key: null, reason });
  if (!s.trim()) return no("the Source cell is empty: it needs the reference's URL or post folder");
  const sup = s.match(/(?:^|[\s(,])(apps\/[\w-]+\/niche\/video\/supplied\/[^\s,)]+)/);
  if (sup) {
    if (sup[1].split("/").includes("..")) return no(`the supplied file ${sup[1]} is not inside the supplied folder`);
    const sha = fileSha ? fileSha(sup[1]) : null;
    if (!sha || !/^[0-9a-f]{12,}$/.test(sha)) return no(`the supplied file ${sup[1]} is not on disk`);
    return { key: `file-${sha.slice(0, 12)}`, reason: null };
  }
  let m = s.match(/tiktok\.com\/[^\s]*?\/video\/(\d+)/i);
  if (m) return { key: `tiktok-${m[1]}`, reason: null };
  m = s.match(/instagram\.com\/(?:[\w.]+\/)?(?:reels?|p)\/([A-Za-z0-9_-]+)/i);
  if (m) return { key: `instagram-${m[1]}`, reason: null };
  m = s.match(/(?:^|[\s(,])((?:research|apps\/[\w-]+\/niche\/batches)\/[^\s,)]+)/);
  if (m) {
    const parts = m[1].replace(/\/+$/, "").split("/").filter(Boolean);
    /* A file in the folder (video.mp4, post.json): its folder is the post. */
    if (parts.length && /\.\w{2,4}$/.test(parts[parts.length - 1])) parts.pop();
    const key = `tiktok-${parts[parts.length - 1] ?? ""}`;
    if (parts.length > 1 && !parts.includes("..") && validReadingKey(key)) return { key, reason: null };
    return no(`the post folder ${m[1]} does not end in a post id`);
  }
  if (/https?:\/\//.test(s)) return no("the Source URL is not a TikTok /video/<id> or an Instagram /reel/<code> or /p/<code> link");
  return no("the Source cell names no TikTok or Instagram URL, no post folder (research/… or apps/<slug>/niche/batches/…) and no supplied file (apps/<slug>/niche/video/supplied/…)");
}

/** The video id an old plan wrote in `Format / variation` (`video-plan reaction, hannah-2026-10-05-reaction-h5`). */
export function videoIdIn(text: string): string | null {
  return text.match(/\b([a-z0-9]+-(?:\d{4}-\d{2}-\d{2}|w\d+-\d{2})-[a-z0-9-]*[a-z0-9])\b/)?.[1] ?? null;
}

/** The row's video idea, and what is wrong with it against the brain (warnings, never a refusal). */
export function videoIdeaOf(c: string[], cols: Columns, brain: BrainValues | null, fileSha?: (rel: string) => string | null): { idea: VideoIdea; warnings: string[] } {
  const rec = cell(c, cols.recreate);
  const recreate: Recreate | null = !rec ? null : /^close\b/i.test(rec) ? "close" : /^structure\b/i.test(rec) ? "structure" : null;
  /* The reference is the Source cell (the eighth column when the header does not name it). */
  const reference = recreate ? referenceKeyOf((c[cols.source ?? 7] ?? "").trim() || null, fileSha) : null;
  const raw: VideoIdea = { type: cell(c, cols.type), hook: cell(c, cols.hook), hookJob: cell(c, cols.hookJob), length: cell(c, cols.length), recreate, reference };
  const idea: VideoIdea = { ...raw, type: raw.type ? raw.type.toLowerCase().replace(/\s+/g, "_") : null, hookJob: raw.hookJob ? raw.hookJob.toLowerCase().replace(/\s+/g, "_") : null, length: raw.length ? raw.length.replace(/\s*s(ec(ond)?s?)?$/i, "").replace(/–/g, "-") : null };
  if (idea.type && brain?.aliases[idea.type]) idea.type = brain.aliases[idea.type];
  const warnings: string[] = [];
  if (!idea.type) warnings.push("a video row needs a Video type");
  else if (brain && !brain.videoTypes.includes(idea.type)) warnings.push(`Video type "${raw.type}" is not in the video brain (${brain.videoTypes.join(", ")})`);
  if (idea.hookJob && brain && !brain.hookJobs.includes(idea.hookJob)) warnings.push(`Hook job "${raw.hookJob}" is not one of the brain's hook jobs`);
  if (idea.length && brain && !brain.lengths.includes(idea.length) && !/^\d+(\.\d+)?$/.test(idea.length)) warnings.push(`Length "${raw.length}" is not a length band (${brain.lengths.join(", ")}) or seconds`);
  if (rec && !recreate) warnings.push(`Recreate "${rec}" is not close or structure`);
  if (reference && !reference.key) warnings.push(`Recreate: ${reference.reason}`);
  return { idea, warnings };
}
