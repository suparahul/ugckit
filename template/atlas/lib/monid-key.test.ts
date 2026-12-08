import assert from "node:assert/strict";
import { test } from "node:test";

import { monidKeyIn } from "./root.ts";

test("a set MONID_API_KEY counts", () => {
  assert.equal(monidKeyIn("MONID_API_KEY=monid_live_abc\n"), true);
  assert.equal(monidKeyIn("OTHER=1\nMONID_API_KEY = \"monid_x\"\n"), true);
});

test("an empty, commented or missing key does not count", () => {
  assert.equal(monidKeyIn(null), false);
  assert.equal(monidKeyIn(""), false);
  assert.equal(monidKeyIn("MONID_API_KEY=\n"), false);
  assert.equal(monidKeyIn("MONID_API_KEY=\"\"\n"), false);
  assert.equal(monidKeyIn("# MONID_API_KEY=monid_x\n"), false);
  assert.equal(monidKeyIn("SUPAGEN_API_KEY=sk_1\n"), false);
});
