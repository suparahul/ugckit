"use client";

/**
 * A list that takes new items calmly: the post grids and the creator list.
 *
 * The live Atlas (components/Live.tsx) asks the server for the page again when
 * new data lands. Without this, a list would come back in its sorted order, so
 * a new top post would push every tile one place on. Here, while the view stays
 * the same (the same filters, sort and page: `view`), the items on screen keep
 * their places and their nodes; an item whose data changed (a creator whose
 * figures came in, a tile whose video landed) changes in place; a new item
 * joins at the end and fades in. An item the server no longer lists leaves (a
 * searched post that the harvest now holds, a post the user ruled out, a tile
 * that a new top post pushed off the page), so a page keeps its size: the new
 * post takes the place at the end. A new view (a filter, a sort, a page, a
 * tab) takes the server's order as it is, with no animation.
 *
 * Each item must render one element (an <li>, a <tr>): the list marks the
 * element of a new item with `data-live-new` for the fade (app/paper.css), and
 * finds it by its place among the list's children.
 */

import { Fragment, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

export type LiveItem = { key: string; node: ReactNode };
type Held = { view: string; src: LiveItem[]; items: LiveItem[]; fresh: Set<string> };

function merge(prev: Held, view: string, next: LiveItem[]): Held {
  if (prev.view !== view) return { view, src: next, items: next, fresh: new Set() };
  const byKey = new Map(next.map((it) => [it.key, it]));
  const kept = prev.items.flatMap((it) => byKey.get(it.key) ?? []);
  const had = new Set(prev.items.map((it) => it.key));
  const added = next.filter((it) => !had.has(it.key));
  return { view, src: next, items: [...kept, ...added], fresh: new Set(added.map((it) => it.key)) };
}

export function LiveList({ as = "ul", view, items, className, style }: { as?: "ul" | "tbody"; view: string; items: LiveItem[]; className?: string; style?: CSSProperties }) {
  const [held, setHeld] = useState<Held>(() => ({ view, src: items, items, fresh: new Set() }));
  /* New props from the server: merge them in during render (React's "state from the last render"), so
     the page never shows the server's order first. */
  let now = held;
  if (held.src !== items || held.view !== view) {
    now = merge(held, view, items);
    setHeld(now);
  }
  const root = useRef<HTMLUListElement & HTMLTableSectionElement>(null);
  useLayoutEffect(() => {
    const el = root.current;
    if (!el || !held.fresh.size) return;
    held.items.forEach((it, i) => {
      const node = el.children[i] as HTMLElement | undefined;
      if (!node || !held.fresh.has(it.key)) return;
      node.setAttribute("data-live-new", "");
      node.addEventListener("animationend", () => node.removeAttribute("data-live-new"), { once: true });
    });
  }, [held]);
  const Tag = as;
  return (
    <Tag ref={root} className={className} style={style} data-live="">
      {now.items.map((it) => <Fragment key={it.key}>{it.node}</Fragment>)}
    </Tag>
  );
}
