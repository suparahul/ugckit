"use client";

/**
 * The live Atlas, in the page: one EventSource on /api/live (lib/live.ts), from
 * the root layout, so it lives across every page.
 *
 *   data  ask the server for the page again (router.refresh). React changes only
 *         what differs: a count, a row whose figures came in. The post grids and
 *         the creator list are LiveLists (components/LiveList.tsx): the items on
 *         screen keep their places and new ones fade in at the end. The scroll,
 *         an open tile and a typed search stay. A hidden tab refreshes when it
 *         is shown again.
 *   go    the agent sent the Atlas to a page: go there.
 *
 * Nothing is drawn. A page framed inside another (`embed=1`, the orb in the
 * Atlas tab) does not listen: its parent does.
 */

import { useRouter } from "next/navigation";
import { useEffect } from "react";

export default function Live() {
  const router = useRouter();
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("embed") === "1") return;
    const es = new EventSource("/api/live");
    let stale = false;
    let last = 0;
    let timer: ReturnType<typeof setTimeout> | null = null;
    const refresh = () => {
      if (document.visibilityState !== "visible") { stale = true; return; }
      /* At most one refresh every two seconds. */
      const wait = Math.max(0, last + 2000 - Date.now());
      if (timer) return;
      timer = setTimeout(() => { timer = null; last = Date.now(); stale = false; router.refresh(); }, wait);
    };
    const onShow = () => { if (stale && document.visibilityState === "visible") refresh(); };
    es.addEventListener("data", refresh);
    es.addEventListener("go", (e) => {
      try {
        const { path } = JSON.parse((e as MessageEvent).data) as { path?: string };
        if (!path || !path.startsWith("/") || path.startsWith("//")) return;
        const here = window.location.pathname + window.location.search + window.location.hash;
        if (path === here) refresh();
        else router.push(path);
      } catch { /* not ours */ }
    });
    document.addEventListener("visibilitychange", onShow);
    return () => { es.close(); if (timer) clearTimeout(timer); document.removeEventListener("visibilitychange", onShow); };
  }, [router]);
  return null;
}
