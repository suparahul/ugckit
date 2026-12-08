/**
 * GET — the live Atlas's event stream (server-sent events, lib/live.ts):
 * `data` when something the pages read changed, `go` with { path } when the agent
 * sent the Atlas to a page. components/Live.tsx listens on every page.
 * A comment line every 25 seconds keeps the connection open.
 */

import { subscribe, type LiveEvent } from "@/lib/live";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export async function GET(request: Request) {
  const enc = new TextEncoder();
  let stop = () => {};
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      const send = (text: string) => { try { controller.enqueue(enc.encode(text)); } catch { stop(); } };
      const off = subscribe((e: LiveEvent) => send(`event: ${e.type}\ndata: ${JSON.stringify(e)}\n\n`));
      const beat = setInterval(() => send(": beat\n\n"), 25_000);
      stop = () => { clearInterval(beat); off(); try { controller.close(); } catch { /* closed already */ } };
      request.signal.addEventListener("abort", () => stop());
      send("retry: 3000\n\n");
    },
    cancel() { stop(); },
  });
  return new Response(stream, {
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      /* no-transform: the server's compression must not hold the events back. */
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
      "X-Accel-Buffering": "no",
    },
  });
}
