/**
 * The competitor slots, inside the phase 3 card (Competitor apps) of the
 * canvas, /app/<slug>/canvas, in place of the card's thumbnail (R1). Five
 * slots: each fills with an app's icon and store name as the search confirms
 * it (state.py app, then scripts/app-icon.sh). While a round runs
 * (research/<p>/searching.json), the empty slots show a slow searching
 * shimmer, so the step reads as alive without a page change. The search's
 * posts are kept on disk and shown nowhere: the Atlas stays on the canvas for
 * the whole step. The slots are keyed by place, so when the live Atlas
 * refreshes the page, nothing moves: a slot that fills takes its class and
 * fades in (app/endproduct.css, .comp__slot.is-filled).
 */

import type { Competitors } from "@/lib/competitors";
import { SLOTS } from "@/lib/competitors";

export function CompetitorSlots({ c }: { c: Competitors }) {
  const empty = Math.max(0, SLOTS - c.slots.length);
  const state = c.confirmed ? "the list is confirmed by you" : c.searching ? `searching${c.keywords.length ? `: ${c.keywords.slice(0, 3).map((k) => `“${k}”`).join(", ")}${c.keywords.length > 3 ? ` and ${c.keywords.length - 3} more` : ""}` : ""}` : c.slots.length ? "you confirm the list in the conversation" : "the search starts after your yes on its cost";
  return (
    <section className="comp comp--card" aria-label="Competitor apps">
      <div className="comp__head">
        <span className="eyebrow" aria-live="polite">{c.slots.length} of {SLOTS} found · {state}</span>
      </div>
      <ol className="comp__row">
        {c.slots.map((s, i) => (
          <li key={i} className="comp__slot is-filled">
            {s.icon ? <img className="comp__icon" src={s.icon} alt="" /> : <span className="comp__icon comp__icon--none" aria-hidden="true">{s.label.slice(0, 1)}</span>}
            <span className="comp__name">{s.label}</span>
            <small className="comp__note">{s.confirmed ? "confirmed" : s.userNamed ? "named by you" : "found"}</small>
          </li>
        ))}
        {Array.from({ length: empty }, (_, i) => (
          <li key={c.slots.length + i} className={`comp__slot${c.searching ? " is-searching" : ""}`} aria-label={c.searching ? "searching" : "empty"}>
            <span className="comp__icon comp__icon--empty" aria-hidden="true" />
            <span className="comp__name comp__name--empty">{c.searching ? "searching…" : "—"}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
