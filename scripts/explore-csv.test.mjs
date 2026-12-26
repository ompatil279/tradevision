import test from "node:test";
import assert from "node:assert/strict";
import { readPrices } from "../frontend/lib/explore-csv.ts";

const header = '"Index Name","Date","Open","High","Low","Close"\r\n';
const old = header + '"NIFTY 50","31 Dec 2025","1,000","1010","990","1005"';
const next = "index,observed_at,open,high,low,close\nNIFTY 50,2025-12-31T20:00:00Z,1005,1020,1000,1010";
const parse = (...files) => readPrices(files, "2026-12-26");
test("combines NSE and archive formats chronologically and removes equal overlaps", () => {
  const data = parse(next, old, old);
  assert.equal(data.duplicates, 1);
  assert.deepEqual(data.rows.map(r => r.day), ["2025-12-31", "2026-01-01"]);
});
test("invalid dates, conflicts, mixed symbols and impossible candles fail as a batch", () => {
  assert.throws(() => parse(old,old.replace("1005","1006")), /Conflicting/);
  assert.throws(() => parse(next,old.replace("NIFTY","OTHER")), /one named/);
  assert.throws(() => parse(old.replace("Dec","Feb")), /Invalid session/);
  assert.throws(() => parse(old.replace("2025","2027")), /Future/);
  assert.throws(() => parse(old.replace("1010","998")), /Inconsistent/);
});
