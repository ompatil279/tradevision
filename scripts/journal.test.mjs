// Run with Node 22.18+ using node --test scripts/journal.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { reviewNotes, journalCsv } from "../frontend/lib/journal.ts";

const notes = [
  { text: "Patience", order: null, at: "2026-12-23T18:29:59Z" },
  { text: "Wait", order: 12, at: "2026-12-23T18:30:00Z" },
  { text: "Review", order: 123, at: "2026-12-24T18:30:00Z" },
];
const orders = [{ id: 12, symbol: "INFY" }];
const review = (q, scope = "all") => reviewNotes(notes, orders, q, scope);

test("combines scope with text, symbol or exact order ID and preserves source order", () => {
  assert.deepEqual(review(" infY "), review("#12", "linked"));
  assert.equal(review("12").length, 1);
  assert.equal(review("infy", "general").length, 0);
  assert.equal(review("PATI", "general")[0].text, "Patience");
  assert.deepEqual(review("", "linked").map(n => n.order), [123, 12]);
  assert.equal(notes[0].order, null);
});

test("includes both selected IST dates and handles open and inverted ranges", () => {
  const range = (from, to) => reviewNotes(notes, orders, "", "all", from, to).map(n => n.text);
  assert.deepEqual(range("2026-12-24", "2026-12-24"), ["Wait"]);
  assert.deepEqual(range("", "2026-12-23"), ["Patience"]);
  assert.deepEqual(range("2026-12-24", ""), ["Review", "Wait"]);
  assert.deepEqual(range("2026-12-25", "2026-12-23"), []);
});

test("exports only selected notes with UTC timestamps and safe CSV cells", () => {
  const csv = journalCsv(review("INFY"));
  assert.ok(csv.includes('"2026-12-23T18:30:00.000Z","12","INFY","Wait"'));
  assert.ok(!csv.includes("Patience"));
  const row = { ...notes[0], symbol: "", text: ' =1,"₹"\nnext' };
  assert.ok(journalCsv([row]).includes(`"","","' =1,""₹""\nnext"`));
});
