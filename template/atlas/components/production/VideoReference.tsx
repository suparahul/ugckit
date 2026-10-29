/**
 * The Reference stage of a recreation video (research/ai-ugc/REFERENCE-INTO-RECIPES-PLAN.md
 * § 4.5), stage 0, before the plan: the reading of the reference video as one document, in
 * the rows of the video page (ATLAS-VIDEO-PAGE-CLEANUP.md § 6). The reference at its range,
 * the mode, the classification in plain words, the beats with their times, the shots, the
 * pace, the cuts, the words on screen, the contact sheets; the transcript, the watching
 * report and the breakdown folded. Read only: the stage has no decision of its own, and what
 * the user wants changed goes through the plan's Send back.
 */

import Link from "next/link";

import Markdown from "@/components/Markdown";
import { referenceStatus, roleWord } from "@/lib/plain-words";
import type { ReferenceView } from "@/lib/video-reference";
import { rangeOf, type Stage } from "@/lib/video-stages";

const secs = (n: number) => (Number.isInteger(n) ? `${n}.0` : n.toFixed(1));
const span = (a: number | null, b: number | null) => (a !== null && b !== null ? rangeOf(a, b) : a !== null ? `${secs(a)} s` : "—");
const words = (s: string | null) => (s ? s.replace(/_/g, " ") : null);
const MODE = { close: ["Close copy", "the timing is pinned"], structure: ["Structure only", "the structure only"] } as const;
const CHANNEL: Record<string, string> = { spoken: "spoken", overlay: "on screen", reaction: "a reaction", visual: "a picture" };

export function ReferenceBar({ s, current, base }: { s: Stage; current: Stage | undefined; base: string }) {
  const st = referenceStatus(s);
  return (
    <div className={`bar is-${st.who}`} id="decide" aria-label="The reference">
      <div className="bar__row">
        <span className="bar__turn">{st.head}</span>
        <span className="bar__say">{st.text}</span>
        {current ? <Link className="bar__now" href={`${base}?stage=${current.n}#stages`}>Go to the current stage, {current.short}</Link> : null}
      </div>
      <p className="bar__hint">The reading has no button of its own: to change what was read, send the plan back with a note.</p>
    </div>
  );
}

/** One row of the document: a label on the left, the content, and the media column when there is one. */
function Row({ t, sub, media, children, id }: { t: string; sub?: string | null; media?: React.ReactNode; children: React.ReactNode; id?: string }) {
  return (
    <li className={`row${media === undefined ? " is-top" : ""}`} id={id}>
      <div className="row__t"><b>{t}</b>{sub ? <span className="tabular">{sub}</span> : null}</div>
      <div className="row__c">{children}</div>
      {media !== undefined ? <div className="row__m">{media}</div> : null}
    </li>
  );
}

export function ReferenceDoc({ r }: { r: ReferenceView }) {
  const rd = r.reading;
  const src = rd?.source;
  const m = rd?.measured;
  const c = rd?.classification;
  const [mode, modeWords] = MODE[r.mode];
  const length = m?.duration ?? (src?.range ? src.range[1] - src.range[0] : null);
  const hard = r.cuts.hard.length ? r.cuts.hard : (m?.cuts ?? []).filter((x) => x.band === "hard").map((x) => x.t);
  const probable = r.cuts.probable.length ? r.cuts.probable : (m?.cuts ?? []).filter((x) => x.band === "probable").map((x) => x.t);
  const sp = m?.speech;
  const fold = (title: string, body: React.ReactNode) => <details className="anatomy vref__fold"><summary>{title}</summary>{body}</details>;
  return (
    <ol className="doc" id="doc" aria-label="The reference, as read">
      <Row t="The reference" sub={length !== null ? `${secs(length)} s` : null} media={r.video ? (
        <figure><video src={r.video} controls playsInline preload="metadata" aria-label="The reference, trimmed" /><figcaption>{src?.range ? `the reference, ${rangeOf(src.range[0], src.range[1])} of the original` : "the reference, trimmed"}</figcaption></figure>
      ) : <p className="row__quiet">{r.key ? "The trimmed reference is not there yet." : "No reference to show."}</p>}>
        <p className="row__kind">{mode}<small>{modeWords}</small></p>
        <p className="row__sees">
          {src?.handle ? <b>{src.handle}</b> : null}{src?.handle ? " · " : null}
          {src?.views !== null && src?.views !== undefined ? `${src.views.toLocaleString("en-US")} views · ` : null}
          {src?.url ? <a href={src.url} target="_blank" rel="noreferrer">the original post</a> : r.key ? <code>{r.key}</code> : null}
        </p>
        {m && (m.fps || m.resolution) ? <p className="row__sound">{[m.resolution, m.fps ? `${m.fps} fps` : null].filter(Boolean).join(" · ")}</p> : null}
        {!r.key ? <p className="sr__hint">{r.words}</p> : !rd ? <p className="sr__hint">Not read yet: the agent runs reference-read on it. The parts below fill in as the files land in <code>{r.dir}</code>.</p> : null}
        {r.from === "brief" ? <p className="sr__hint">The reading the brief names.</p> : null}
      </Row>

      {c ? (
        <Row t="What it is" sub={words(c.lane)}>
          {c.hook ? (
            <p className="row__sees"><b>The hook:</b> {words(c.hook.job) ?? "a hook job not named"}{c.hook.channel ? `, ${CHANNEL[c.hook.channel] ?? c.hook.channel}` : ""}.</p>
          ) : null}
          {c.hook?.spoken ? <p className="row__on">“{c.hook.spoken}”<small>said</small></p> : null}
          {c.hook?.overlay ? <p className="row__on">“{c.hook.overlay}”<small>on screen</small></p> : null}
          {c.fit === "local_candidate" || (!c.recipe && c.localCandidate) ? (
            <p className="row__src"><b>Not one of the eight recipes:</b> a local candidate, this video is an experiment.{c.localCandidate?.id ? <> <code>{c.localCandidate.id}</code></> : null}{c.localCandidate?.definition ? ` ${c.localCandidate.definition}` : ""}{c.localCandidate?.why ? <> <em>Why no recipe fits:</em> {c.localCandidate.why}</> : null}</p>
          ) : c.recipe ? <p className="row__src"><b>The recipe:</b> {words(c.recipe.replace(/^local:[^:]+:/, ""))}{c.recipe.startsWith("local:") ? " (a local pattern of this app)" : ""}.</p> : <p className="row__src">No recipe named yet.</p>}
          {c.filmingFormat ? <p className="row__sees">Filmed as {words(c.filmingFormat)}.</p> : null}
          {c.product && (c.product.role || c.product.timing) ? <p className="row__sees"><b>The product:</b> {[c.product.role, c.product.timing].filter(Boolean).join(", ")}.</p> : null}
          {c.conflicts.length ? <ul className="vst__notes">{c.conflicts.map((x, i) => <li key={i}>{x}</li>)}</ul> : null}
        </Row>
      ) : null}

      {c?.beats.length ? (
        <Row t="The beats" sub={`${c.beats.length}`}>
          <div className="vst__table vref__table" role="table" aria-label="The beats of the reference">
            <div className="vst__row vref__row vst__row--head" role="row">{["Time", "Role", "Words", "What happens"].map((h) => <span key={h} role="columnheader">{h}</span>)}</div>
            {c.beats.map((b, i) => (
              <div key={i} className="vst__row vref__row" role="row">
                <span role="cell" className="tabular">{span(b.start, b.end)}</span>
                <span role="cell">{roleWord(b.role) ?? "—"}{b.shots.length ? <small> · {b.shots.join(", ")}</small> : null}</span>
                <span role="cell">{b.words ? `“${b.words}”` : "—"}</span>
                <span role="cell">{b.action ?? "—"}{b.productSeen ? " · the product is seen" : ""}</span>
              </div>
            ))}
          </div>
        </Row>
      ) : null}

      {m?.shots.length ? (
        <Row t="The shots" sub={`${m.shots.length}`}>
          <div className="vst__table vref__table" role="table" aria-label="The shots of the reference">
            <div className="vst__row vref__row vst__row--head" role="row">{["Time", "Framing", "Camera", "What is seen"].map((h) => <span key={h} role="columnheader">{h}</span>)}</div>
            {m.shots.map((s) => (
              <div key={s.id} className="vst__row vref__row" role="row">
                <span role="cell" className="tabular">{span(s.start, s.end)}</span>
                <span role="cell">{words(s.framing) ?? "—"}</span>
                <span role="cell">{words(s.camera) ?? "—"}</span>
                <span role="cell">{[s.subject, s.action].filter(Boolean).join(": ") || "—"}</span>
              </div>
            ))}
          </div>
        </Row>
      ) : null}

      {sp || rd?.limits ? (
        <Row t="The pace">
          {sp ? <p className="row__sees tabular">{[sp.wpm !== null ? `${sp.wpm} words a minute` : null, sp.articulationWpm !== null ? `${sp.articulationWpm} while speaking` : null, sp.silencePct !== null ? `${sp.silencePct}% silence` : null, sp.longestPause !== null ? `longest pause ${sp.longestPause} s` : null].filter(Boolean).join(" · ")}</p> : null}
          {rd?.limits && r.mode === "close" ? <p className="sr__hint">A close copy keeps the length{rd.limits.length !== null ? ` (${secs(rd.limits.length)} s)` : ""}, each cut within {rd.limits.cutTolerance ?? "?"} s, and the pace within {rd.limits.paceTolerance !== null ? `${Math.round(rd.limits.paceTolerance * 100)}%` : "?"}.</p> : null}
        </Row>
      ) : null}

      {hard.length || probable.length ? (
        <Row t="The cuts" sub={`${hard.length + probable.length}`}>
          {hard.length ? <p className="row__sees tabular"><b>Hard:</b> {hard.map((t) => `${secs(t)} s`).join(", ")}</p> : null}
          {probable.length ? <p className="row__sees tabular"><b>Probable:</b> {probable.map((t) => `${secs(t)} s`).join(", ")}</p> : null}
          {r.cuts.candidate.length ? <p className="sr__hint">{r.cuts.candidate.length} more candidate{r.cuts.candidate.length === 1 ? "" : "s"}, not counted as cuts.</p> : null}
        </Row>
      ) : null}

      {m?.overlays.length ? (
        <Row t="On screen" sub={`${m.overlays.length}`}>
          {m.overlays.map((o, i) => <p key={i} className="row__on">“{o.text}”<small>{span(o.start, o.end)}{o.position ? `, ${o.position}` : ""}</small></p>)}
        </Row>
      ) : null}

      {r.sheets.length ? (
        <Row t="Contact sheets" sub={`${r.sheets.length}`}>
          <div className="vref__sheets">{r.sheets.map((u, i) => <a key={u} href={u} target="_blank" rel="noreferrer"><img src={u} alt={`Contact sheet ${i + 1}`} loading="lazy" /></a>)}</div>
        </Row>
      ) : null}

      {r.check || rd?.limitations.length ? (
        <Row t="The check">
          {r.check ? <p className="row__sees">{r.check.ok && r.check.current ? "The reading passed its check." : !r.check.current ? "The check is for an older reading.json." : "The check found problems."}{r.check.ts ? <small> {r.check.ts.slice(0, 16).replace("T", " ")}</small> : null}</p> : null}
          {r.check?.problems.length ? <ul className="vst__notes">{r.check.problems.map((x, i) => <li key={i} className="is-bad">{x}</li>)}</ul> : null}
          {r.check?.notes.length ? <ul className="vst__notes">{r.check.notes.map((x, i) => <li key={i}>{x}</li>)}</ul> : null}
          {rd?.limitations.length ? <ul className="vst__notes">{rd.limitations.map((x, i) => <li key={i}>{x}</li>)}</ul> : null}
        </Row>
      ) : null}

      {r.transcript || r.prosody || r.analysis || r.breakdown ? (
        <Row t="As written">
          {r.transcript ? fold("The transcript", <pre className="vref__text">{r.transcript}</pre>) : null}
          {r.prosody ? fold("The pace, measured", <pre className="vref__text">{r.prosody}</pre>) : null}
          {r.analysis ? fold("The watching report", <Markdown text={r.analysis} className="vreview" />) : null}
          {r.breakdown ? fold("The breakdown", <Markdown text={r.breakdown} className="vreview" />) : null}
        </Row>
      ) : null}
    </ol>
  );
}
