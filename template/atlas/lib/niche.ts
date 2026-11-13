/**
 * The niche of an app: apps/<slug>/niche/. Two parts are read here.
 *
 *   The searches: data/niche-<slug>.json, built by scripts/build-niche.mjs
 *   from niche/searches/ (the Photo tab pages, the general search pages and
 *   any apidojo keyword files) and, when the user said yes to Instagram,
 *   niche/instagram/searches/ (the hashtag pages).
 *   The batches: niche/batches/<date>/, what you brought from your own scroll
 *   and the agent pulled through Monid — LINKS.md (verbatim), posts.raw.json,
 *   <handle>/<id>/slide-NN.jpg (a video: cover.jpg and video.mp4), BATCH.md (the read). Read live.
 *
 * The findings trio (learnings.md, anatomy.md, architecture.md) is read by
 * the niche page itself, section by section.
 */

import { join } from "node:path";

import { batchKindOf, batchMediaOf, batchSlideCount, nicheDetailOf, scrollDetailOf, type NicheDetail, type NichePost } from "./niche-posts";
import type { Platform } from "./platform";
import { appDir, exists, listDirs, listFiles, mtimeOf, readJson, readJsonCached, readText, tableOf } from "./root";

export type { NichePost } from "./niche-posts";

export type NicheData = {
  builtAt: string;
  slug: string;
  files: number;
  totals: { rows: number; posts: number; slideshows: number; videos: number; handles: number; /** Absent: all TikTok. */ platforms?: Partial<Record<Platform, number>> };
  keywords: string[];
  windows: string[];
  posts: NichePost[];
  notes?: string[];
};

const cache = new Map<string, { at: number; data: NicheData }>();

export function getNiche(slug: string): NicheData | null {
  if (!/^[\w.-]+$/.test(slug)) return null;
  const p = join(process.cwd(), "data", `niche-${slug}.json`);
  const at = mtimeOf(p);
  if (!at) return null;
  const hit = cache.get(slug);
  if (hit && hit.at === at) return hit.data;
  const data = readJson<NicheData>(p);
  if (!data) return null;
  cache.set(slug, { at, data });
  return data;
}

/* --------------------------------------------------------------- batches */

export type BatchPost = {
  handle: string;
  id: string;
  date: string | null;
  views: number;
  likes: number;
  comments: number;
  shares: number;
  saves: number;
  slideCount: number;
  caption: string;
  sound: string | null;
  /** The slides on disk, as /media URLs; for a video, its cover.jpg. */
  slides: string[];
  /** A video's video.mp4 on disk, as a /media URL; null when it is not there. */
  video: string | null;
  url: string;
  kind: "slideshow" | "video";
};

export type Batch = {
  date: string;
  dir: string;
  /** The lines of LINKS.md that carry a link or a handle, verbatim. */
  links: string[];
  /** BATCH.md exists: the agent read the posts. */
  read: boolean;
  posts: BatchPost[];
};

/** The first markdown table of a text: its contiguous run of "|" lines. */
const firstTable = (text: string) => {
  const lines = text.split("\n");
  const start = lines.findIndex((l) => /^\|/.test(l));
  if (start < 0) return "";
  const end = lines.findIndex((l, i) => i > start && !/^\|/.test(l));
  return lines.slice(start, end < 0 ? undefined : end).join("\n");
};

const num = (v: unknown) => Number(String(v ?? "0").replace(/,/g, "")) || 0;

function readBatch(slug: string, date: string): Batch {
  const dir = join(appDir(slug), "niche", "batches", date);
  const base = `/media/apps/${encodeURIComponent(slug)}/niche/batches/${encodeURIComponent(date)}`;
  const links = (readText(join(dir, "LINKS.md")) ?? "").split("\n").map((l) => l.trim()).filter((l) => /tiktok\.com|^@[\w.]+|^https?:\/\//.test(l) && !/^#/.test(l));
  const read = exists(join(dir, "BATCH.md"));
  type Raw = { id?: string; title?: string; views?: unknown; likes?: unknown; comments?: unknown; shares?: unknown; bookmarks?: unknown; uploadedAtFormatted?: string; song?: { title?: string; artist?: string } | null; channel?: { username?: string } | null; images?: unknown[]; inputSource?: string; postPage?: string };
  const raws: Raw[] = [];
  /* The raw scrapes are large and written once: parsed once per change (lib/root.ts). Read only. */
  const rawFile = readJsonCached<Raw[] | { items?: Raw[] }>(join(dir, "posts.raw.json"));
  if (Array.isArray(rawFile)) raws.push(...rawFile);
  for (const f of listFiles(dir).filter((f) => /\.profile\.raw\.json$/.test(f))) {
    const j = readJsonCached<Raw[] | { items?: Raw[] }>(join(dir, f));
    raws.push(...(Array.isArray(j) ? j : j?.items ?? []));
  }
  const posts = new Map<string, BatchPost>();
  /* The BATCH.md table (the first table in the file) names every post that was read; the raw scrape adds the caption and the sound. */
  const table = read ? tableOf(firstTable(readText(join(dir, "BATCH.md")) ?? "")) : { head: [], rows: [] as string[][] };
  for (const r of table.rows) {
    const m = r[0]?.match(/@([\w.]+)/);
    const id = r[1]?.match(/\d{15,}/)?.[0];
    if (!m || !id) continue;
    const kind = batchKindOf(r[8], r[13]);
    posts.set(id, { handle: m[1], id, date: r[2] || null, views: num(r[3]), likes: num(r[4]), comments: num(r[5]), shares: num(r[6]), saves: num(r[7]), slideCount: batchSlideCount(r[8], kind), caption: "", sound: r[12] || null, slides: [], video: null, url: `https://www.tiktok.com/@${m[1]}/${kind === "video" ? "video" : "photo"}/${id}`, kind });
  }
  for (const raw of raws) {
    if (!raw.id) continue;
    const handle = raw.channel?.username ?? raw.inputSource?.match(/@([\w.]+)/)?.[1] ?? "";
    const have = posts.get(raw.id);
    const kind = Array.isArray(raw.images) && raw.images.length ? "slideshow" : "video";
    const p: BatchPost = have ?? { handle, id: raw.id, date: raw.uploadedAtFormatted?.slice(0, 10) ?? null, views: num(raw.views), likes: num(raw.likes), comments: num(raw.comments), shares: num(raw.shares), saves: num(raw.bookmarks), slideCount: kind === "slideshow" ? raw.images!.length : 0, caption: "", sound: null, slides: [], video: null, url: `https://www.tiktok.com/@${handle}/${kind === "video" ? "video" : "photo"}/${raw.id}`, kind };
    p.caption ||= raw.title ?? "";
    p.sound ||= raw.song ? [raw.song.title, raw.song.artist].filter(Boolean).join(" — ") : null;
    if (!have && handle) posts.set(raw.id, p);
  }
  for (const p of posts.values()) {
    const d = join(dir, p.handle, p.id);
    if (exists(d)) {
      const m = batchMediaOf(listFiles(d), `${base}/${encodeURIComponent(p.handle)}/${p.id}`);
      /* A video has no slides; its cover stands for it, and its video.mp4 plays. */
      p.slides = m.slides.length ? m.slides : m.cover ? [m.cover] : [];
      p.video = m.video;
      if (!p.slideCount && p.kind === "slideshow") p.slideCount = m.slides.length;
    }
  }
  /* A batch with no table and no raw file: the folders themselves. */
  if (!posts.size) {
    for (const h of listDirs(dir)) for (const id of listDirs(join(dir, h))) {
      const m = batchMediaOf(listFiles(join(dir, h, id)), `${base}/${encodeURIComponent(h)}/${id}`);
      posts.set(id, { handle: h, id, date: null, views: 0, likes: 0, comments: 0, shares: 0, saves: 0, slideCount: m.slides.length, caption: "", sound: null, slides: m.slides, video: null, url: `https://www.tiktok.com/@${h}/photo/${id}`, kind: "slideshow" });
    }
  }
  /* The posts that were read (the table's rows, with slides on disk) first, newest first; the rest of a profile scrape after them. */
  const rank = (p: BatchPost) => (p.slides.length || p.video ? 0 : 1);
  return { date, dir, links, read, posts: [...posts.values()].sort((a, b) => rank(a) - rank(b) || (b.date ?? "").localeCompare(a.date ?? "")) };
}

/** Every batch, newest first. */
export function listBatches(slug: string): Batch[] {
  if (!/^[\w.-]+$/.test(slug)) return [];
  return listDirs(join(appDir(slug), "niche", "batches")).sort().reverse().map((d) => readBatch(slug, d));
}

/** The newest batch alone, or null: the home base shows only it, and reads no other. */
export function newestBatch(slug: string): Batch | null {
  if (!/^[\w.-]+$/.test(slug)) return null;
  const d = listDirs(join(appDir(slug), "niche", "batches")).sort().reverse()[0];
  return d ? readBatch(slug, d) : null;
}

/* ---------------------------------------------------------------- detail */

/**
 * One niche post for its detail page: a searched post (TikTok or Instagram) or,
 * failing that, a post from a read batch of your own scroll (TikTok). With the
 * other posts of the same handle on the same platform, most views (or likes) first.
 */
export function getNicheDetail(slug: string, platform: Platform, id: string): { post: NicheDetail; more: NicheDetail[] } | null {
  const posts = getNiche(slug)?.posts ?? [];
  const scrolled = platform === "tiktok" ? listBatches(slug).filter((b) => b.read).flatMap((b) => b.posts.filter((p) => p.slides.length || p.video)) : [];
  const post = nicheDetailOf(posts, platform, id) ?? (() => { const b = scrolled.find((p) => p.id === id); return b ? scrollDetailOf(b) : null; })();
  if (!post) return null;
  /* A searched post whose slides were also pulled into a batch shows those slides (and its first slide as the cover). */
  if (platform === "tiktok" && !post.slides.length) {
    /* The same post can sit in more than one batch; the copy with the most slides wins. */
    const onDisk = listBatches(slug).flatMap((b) => b.posts).filter((p) => p.id === id && p.slides.length).sort((a, b) => b.slides.length - a.slides.length)[0];
    if (onDisk) { post.slides = onDisk.slides; post.cover = post.cover ?? onDisk.slides[0]; }
  }
  const ids = new Set(posts.filter((p) => (p.platform ?? "tiktok") === platform && p.handle === post.handle && p.id !== id).map((p) => p.id));
  const more = [...ids].map((x) => nicheDetailOf(posts, platform, x)!)
    .concat(scrolled.filter((p) => p.handle === post.handle && p.id !== id && !ids.has(p.id)).map(scrollDetailOf))
    .sort((a, b) => (b.views ?? -1) - (a.views ?? -1) || (b.likes ?? -1) - (a.likes ?? -1));
  return { post, more };
}
