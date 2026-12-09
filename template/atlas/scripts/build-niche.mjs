#!/usr/bin/env node
/**
 * build-niche.mjs — one data/niche-<slug>.json per app, from the keyword
 * searches of the niche phase.
 *
 * These shapes are read, all unchanged from the tools that write them:
 *   apps/<slug>/niche/searches/photo.<kw>.p<N>.json   TikHub fetch_search_photo pages
 *                                                     (item_list[], slides in imagePost.images)
 *   apps/<slug>/niche/searches/general.<kw>[.<variant>].p<N>.json
 *                                                     TikHub fetch_general_search_result pages
 *                                                     (data[].aweme_info), window GENERAL
 *   apps/<slug>/niche/searches/<YYYY-MM-DD>/{photo,general}.*.json
 *                                                     an older read moved aside so a new run fetches fresh
 *                                                     pages; its posts stay, a post read again keeps the
 *                                                     newest numbers, a general read is window GENERAL_<date>
 *   apps/<slug>/niche/searches/<kw>.<RANGE>.json      the apidojo keyword search array
 *   apps/<slug>/niche/instagram/searches/hashtag.<kw>.<top|recent>.p<N>.json
 *                                                     TikHub Instagram fetch_hashtag_posts pages
 *                                                     (output.data.items[]), windows IG_TOP, IG_RECENT
 *   apps/<slug>/niche/batches/<date>/posts.raw.json and <handle>.profile*.raw.json
 *                                                     the apidojo arrays niche-fetch.sh writes, window
 *                                                     BATCH_<date>; `held` says whether the video or
 *                                                     slides are on disk or the post is metadata only
 * Covers under apps/<slug>/niche/covers/<id>.jpg (TikTok) and
 * niche/instagram/covers/<id>.jpg (Instagram) are served by /media;
 * scripts/niche-import.sh fetches them. A post found by two searches is one post
 * with both names on it (the page merges). The R1 and R2 searches of the competitor
 * apps (research/<slug>/searches/) are not read: their posts are shown nowhere, only
 * their creators, on the Atlas page. The Instagram pages hold raw control
 * characters inside strings, so every file is read leniently (lib/niche-posts.ts).
 *
 *   node scripts/build-niche.mjs [--verbose]
 */

import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, unlinkSync, writeFileSync } from "node:fs";
import { basename, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { batchMediaOf, generalItems, generalPost, igItems, igPost, lenientJson } from "../lib/niche-posts.ts";

const HERE = dirname(fileURLToPath(import.meta.url));
const ATLAS = resolve(HERE, "..");
const ROOT = process.env.ATLAS_ROOT ? resolve(process.env.ATLAS_ROOT) : resolve(ATLAS, "..");
const APPS = join(ROOT, "apps");
const verbose = process.argv.includes("--verbose");

const readJson = (p) => { try { return lenientJson(readFileSync(p, "utf8")); } catch { return null; } };
const listJson = (dir) => (existsSync(dir) ? readdirSync(dir).filter((f) => f.endsWith(".json")).sort().map((f) => join(dir, f)) : []);
/* When a file was read: the date of its dated folder (searches/<YYYY-MM-DD>/, batches/<date>/), else the file's mtime. */
/** The age cut of the Photo tab: twelve months, as scripts/research_rows.py PHOTO_MAX_AGE_DAYS. */
const PHOTO_MAX_AGE_DAYS = 365;
const photoTooOld = (t) => { const ts = Number(t ?? 0); return ts > 0 && Date.now() / 1000 - ts > PHOTO_MAX_AGE_DAYS * 86400; };
const readAtOf = (file) => { const d = basename(dirname(file)).match(/^\d{4}-\d{2}-\d{2}/); return d ? d[0] : statSync(file).mtime.toISOString(); };

function build(slug) {
  const nicheDir = join(APPS, slug, "niche");
  /* A cover on disk, by platform: TikTok's in niche/covers/, Instagram's in niche/instagram/covers/. */
  const coverUrl = (id, platform = "tiktok") => {
    const rel = platform === "instagram" ? `instagram/covers/${id}.jpg` : `covers/${id}.jpg`;
    return existsSync(join(nicheDir, rel)) ? `/media/apps/${slug}/niche/${rel}` : null;
  };
  const igFiles = listJson(join(nicheDir, "instagram", "searches")).filter((f) => /\/hashtag\.[^/]+\.json$/.test(f));
  /* An older read of the general search or the Photo tab, moved aside to searches/<YYYY-MM-DD>/ so a new run fetches fresh
     pages, still counts: its posts stay in the catalog, and a post found again takes the newer numbers. */
  const sdir = join(nicheDir, "searches");
  const archived = existsSync(sdir) ? readdirSync(sdir).filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d)).sort().flatMap((d) => listJson(join(sdir, d)).filter((f) => /\/(general|photo)\./.test(f))) : [];
  const files = [...archived, ...listJson(sdir)];
  if (!files.length && !igFiles.length) return null;
  const posts = [];
  const notes = [];

  /* The Photo tab pages, grouped by keyword and de-duplicated across pages. The tab has no date filter on the
     server: a slideshow older than twelve months is dropped here, as in R1 and R2 (scripts/research_rows.py). */
  const photoByKw = new Map();
  for (const file of files.filter((f) => /\/photo\./.test(f))) {
    const kw = file.split("/").pop().split(".")[1];
    const res = readJson(file);
    if (!res) { notes.push(`${file.split("/").pop()}: not JSON`); continue; }
    const list = photoByKw.get(kw) ?? new Map();
    const readAt = readAtOf(file);
    for (const it of res.item_list ?? []) if (it?.id && !photoTooOld(it.createTime) && (!list.has(it.id) || readAt > list.get(it.id)._readAt)) list.set(it.id, { ...it, _readAt: readAt });
    photoByKw.set(kw, list);
  }
  for (const [keyword, list] of photoByKw) {
    for (const it of list.values()) {
      const images = it.imagePost?.images ?? [];
      const s = it.statsV2 ?? {};
      const n = (k) => Number(s[k] ?? it.stats?.[k] ?? 0);
      const views = n("playCount"), saves = n("collectCount");
      const handle = it.author?.uniqueId ?? "";
      const local = coverUrl(it.id);
      posts.push({ id: it.id, keyword, window: "PHOTO_TAB", handle, mediaType: "slideshow", slideCount: images.length, views, likes: n("diggCount"), comments: n("commentCount"), saves, shares: n("shareCount"), saveRate: views > 0 ? saves / views : 0, date: new Date((it.createTime ?? 0) * 1000).toISOString().slice(0, 10), caption: (it.desc ?? "").replace(/\s+/g, " ").trim(), cover: local ?? images[0]?.imageURL?.urlList?.[0] ?? it.imagePost?.cover?.imageURL?.urlList?.[0] ?? null, coverLocal: !!local, url: `https://www.tiktok.com/@${handle}/photo/${it.id}`, readAt: it._readAt });
    }
  }

  /* The general search pages, grouped by keyword; a post on two pages keeps the row of its newest read
     (ties: the most views). The window carries the read date, GENERAL_<YYYY-MM-DD>, so each read can be
     filtered on its own. */
  const generalByKw = new Map();
  for (const file of files.filter((f) => /\/general\./.test(f))) {
    const kw = file.split("/").pop().split(".")[1];
    const res = readJson(file);
    if (!res) { notes.push(`${file.split("/").pop()}: not JSON`); continue; }
    const list = generalByKw.get(kw) ?? new Map();
    const readAt = readAtOf(file);
    for (const a of generalItems(res)) {
      const p = { ...generalPost(a, kw), window: `GENERAL_${readAt.slice(0, 10)}`, readAt };
      const prev = list.get(p.id);
      if (!prev || p.readAt > prev.readAt || (p.readAt === prev.readAt && p.views > prev.views)) list.set(p.id, p);
    }
    generalByKw.set(kw, list);
  }
  for (const list of generalByKw.values()) {
    for (const p of list.values()) {
      const local = coverUrl(p.id);
      posts.push({ ...p, cover: local ?? p.cover, coverLocal: !!local });
    }
  }

  /* The Instagram hashtag pages: hashtag.<kw>.<top|recent>.p<N>.json, de-duplicated per keyword and feed. */
  const igByKey = new Map();
  for (const file of igFiles) {
    const [, kw, feed] = file.split("/").pop().split(".");
    const res = readJson(file);
    if (!res) { notes.push(`instagram/${file.split("/").pop()}: not JSON`); continue; }
    const key = `${kw}\t${feed}`;
    const list = igByKey.get(key) ?? new Map();
    for (const it of igItems(res)) {
      const p = igPost(it, kw, `IG_${String(feed).toUpperCase()}`);
      if (p && !list.has(p.id)) list.set(p.id, p);
    }
    igByKey.set(key, list);
  }
  for (const list of igByKey.values()) {
    for (const p of list.values()) {
      const local = coverUrl(p.id, "instagram");
      posts.push({ ...p, cover: local ?? p.cover, coverLocal: !!local });
    }
  }

  /* The apidojo keyword files: <kw>.<RANGE>.json. In-file duplicates keep the row with the most views. */
  for (const file of files.filter((f) => !/\/(photo|general)\./.test(f))) {
    const [keyword, window] = file.split("/").pop().replace(/\.json$/, "").split(".");
    const rows = readJson(file);
    if (!Array.isArray(rows)) { notes.push(`${file.split("/").pop()}: not an array`); continue; }
    const byId = new Map();
    for (const r of rows) { if (!r?.id) continue; const prev = byId.get(r.id); if (!prev || (r.views ?? 0) > (prev.views ?? 0)) byId.set(r.id, r); }
    for (const r of byId.values()) {
      const images = Array.isArray(r.images) ? r.images : [];
      const slideshow = images.length > 0;
      const views = Number(r.views ?? 0), saves = Number(r.bookmarks ?? 0);
      const local = coverUrl(r.id);
      posts.push({ id: r.id, keyword, window: window ?? "SEARCH", handle: r.channel?.username ?? "", mediaType: slideshow ? "slideshow" : "video", slideCount: slideshow ? images.length : null, views, likes: Number(r.likes ?? 0), comments: Number(r.comments ?? 0), saves, shares: Number(r.shares ?? 0), saveRate: views > 0 ? saves / views : 0, date: (r.uploadedAtFormatted ?? "").slice(0, 10), caption: (r.title ?? "").replace(/\s+/g, " ").trim(), cover: local ?? (slideshow ? images[0]?.url : r.video?.cover) ?? null, coverLocal: !!local, url: r.postPage ?? (r.channel?.username ? `https://www.tiktok.com/@${r.channel.username}/${slideshow ? "photo" : "video"}/${r.id}` : ""), readAt: readAtOf(file) });
    }
  }

  /* The batches: niche/batches/<date>/posts.raw.json and every <handle>.profile*.raw.json, the posts a
     fetch pulled and every post of a profile scrape, window BATCH_<date>. A post whose video.mp4 or
     slide-NN.jpg is on disk under <handle>/<id>/ is held; the rest are metadata only. They go first,
     so a post that a search also found keeps its held mark on the page. */
  const batchPosts = [];
  const batchRoot = join(nicheDir, "batches");
  /* A batch folder holding a .not-niche file is a reference read for another purpose (a format study,
     off-niche on purpose); it stays on disk and out of the niche page. */
  const batchDates = existsSync(batchRoot) ? readdirSync(batchRoot).filter((d) => /^\d{4}-\d{2}-\d{2}/.test(d) && !existsSync(join(batchRoot, d, ".not-niche"))).sort() : [];
  for (const date of batchDates) {
    const bdir = join(batchRoot, date);
    /* A post dropped as off-niche (niche-raw.py drop -> dropped.tsv) stays in the paid profile files but not on the page. */
    const dfile = join(bdir, "dropped.tsv");
    const dropped = new Set(existsSync(dfile) ? readFileSync(dfile, "utf8").split("\n").map((l) => l.split("\t")[0].trim()).filter(Boolean) : []);
    const byId = new Map();
    for (const file of readdirSync(bdir).filter((f) => /^(posts|.+\.profile\d*)\.raw\.json$/.test(f))) {
      const rows = readJson(join(bdir, file));
      if (!Array.isArray(rows)) { notes.push(`batches/${date}/${file}: not an array`); continue; }
      for (const r of rows) { if (!r?.id || !r.channel?.username || dropped.has(String(r.id))) continue; const prev = byId.get(r.id); if (!prev || (r.views ?? 0) > (prev.views ?? 0)) byId.set(r.id, r); }
    }
    for (const r of byId.values()) {
      const handle = r.channel.username;
      const images = Array.isArray(r.images) ? r.images : [];
      const slideshow = images.length > 0;
      const pdir = join(bdir, handle, String(r.id));
      const held = existsSync(join(pdir, "video.mp4")) ? "video" : existsSync(join(pdir, "slide-01.jpg")) ? "slides" : "metadata";
      const views = Number(r.views ?? 0), saves = Number(r.bookmarks ?? 0);
      const media = existsSync(pdir) ? batchMediaOf(readdirSync(pdir), `/media/apps/${slug}/niche/batches/${date}/${encodeURIComponent(handle)}/${r.id}`) : null;
      /* The cover: the one the searches saved, else the cover.jpg in the post's own folder. */
      const local = coverUrl(r.id) ?? media?.cover ?? null;
      batchPosts.push({ id: r.id, keyword: "batch", window: `BATCH_${date}`, handle, mediaType: slideshow ? "slideshow" : "video", slideCount: slideshow ? images.length : null, views, likes: Number(r.likes ?? 0), comments: Number(r.comments ?? 0), saves, shares: Number(r.shares ?? 0), saveRate: views > 0 ? saves / views : 0, date: (r.uploadedAtFormatted ?? "").slice(0, 10), caption: (r.title ?? "").replace(/\s+/g, " ").trim(), cover: local ?? (slideshow ? images[0]?.url : r.video?.cover) ?? null, coverLocal: !!local, url: r.postPage ?? `https://www.tiktok.com/@${handle}/${slideshow ? "photo" : "video"}/${r.id}`, held, ...(media?.video ? { video: media.video } : {}), durationS: slideshow ? null : Number(r.video?.duration ?? 0) || null, readAt: date.slice(0, 10) });
    }
  }
  posts.unshift(...batchPosts);

  /* One post, one set of numbers: every row of a post (one per keyword, window or batch that found it)
     carries the counts of its newest read (ties: the most views), and a row that repeats a post's
     keyword and window is dropped. */
  const newest = new Map();
  for (const p of posts) {
    const k = `${p.platform ?? "tiktok"}:${p.id}`, b = newest.get(k);
    if (!b || (p.readAt ?? "") > (b.readAt ?? "") || ((p.readAt ?? "") === (b.readAt ?? "") && (p.views ?? -1) > (b.views ?? -1))) newest.set(k, p);
  }
  const rowSeen = new Set();
  for (let i = 0; i < posts.length; i++) {
    const p = posts[i], k = `${p.platform ?? "tiktok"}:${p.id}`, rk = `${k}\t${p.keyword}\t${p.window}`;
    if (rowSeen.has(rk)) { posts.splice(i--, 1); continue; }
    rowSeen.add(rk);
    const b = newest.get(k);
    if (b !== p) for (const f of ["views", "likes", "comments", "saves", "shares", "saveRate"]) p[f] = b[f];
  }

  const key = (p) => `${p.platform ?? "tiktok"}:${p.id}`;
  const ids = new Set(posts.map(key));
  const slides = new Set(posts.filter((p) => p.mediaType === "slideshow").map(key));
  const platforms = {};
  for (const k of ids) { const pf = k.split(":")[0]; platforms[pf] = (platforms[pf] ?? 0) + 1; }
  const out = {
    builtAt: new Date().toISOString(),
    slug,
    files: files.length + igFiles.length,
    totals: { rows: posts.length, posts: ids.size, slideshows: slides.size, videos: ids.size - slides.size, handles: new Set(posts.map((p) => `${p.platform ?? "tiktok"}:${p.handle}`)).size, platforms },
    keywords: [...new Set(posts.map((p) => p.keyword))].sort(),
    windows: [...new Set(posts.map((p) => p.window))].sort(),
    posts,
    notes,
  };
  mkdirSync(join(ATLAS, "data"), { recursive: true });
  writeFileSync(join(ATLAS, "data", `niche-${slug}.json`), JSON.stringify(out, null, verbose ? 1 : 0));
  const split = Object.keys(platforms).length > 1 || platforms.instagram ? `; ${Object.entries(platforms).map(([pf, c]) => `${c} ${pf === "instagram" ? "Instagram" : "TikTok"}`).join(", ")}` : "";
  console.log(`niche ${slug}: ${out.files} files, ${out.totals.rows} rows, ${out.totals.posts} posts (${out.totals.slideshows} slideshows, ${out.totals.videos} videos${split}), ${out.totals.handles} handles → data/niche-${slug}.json`);
  for (const nte of notes) console.log(`  · ${nte}`);
  return out;
}

const slugs = new Set(existsSync(APPS) ? readdirSync(APPS).filter((d) => !d.startsWith(".") && d !== "EXAMPLE") : []);
let built = 0;
const kept = new Set();
for (const slug of [...slugs].sort()) if (build(slug)) { built++; kept.add(slug); }
if (!built) console.log("niche: no searches yet under apps/<slug>/niche/searches/ — the niche page opens at the niche phase");

/* A built file whose searches are gone is stale: the niche page must not count posts that no longer exist. */
const DATA = join(ATLAS, "data");
if (existsSync(DATA)) {
  for (const f of readdirSync(DATA)) {
    const m = f.match(/^niche-([\w.-]+)\.json$/);
    if (m && !kept.has(m[1])) {
      unlinkSync(join(DATA, f));
      console.log(`niche ${m[1]}: no searches any more — data/${f} removed`);
    }
  }
}
