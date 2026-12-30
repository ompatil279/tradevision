import test from "node:test";
import assert from "node:assert/strict";
import { recoveryCSV, returnCSV } from "../frontend/lib/risk-export.ts";
const p = {
  title: " =2+2",
  source: 'Index, "daily"',
  currency: "INR",
  start: "2025-01-01",
  end: "2025-01-02",
};
test("protect source text and retain numeric losses with blank recovery", () => {
  const csv = recoveryCSV(p, [
    { peak: p.start, trough: p.end, recovered: null, depth: -25, bars: 1 },
  ]);
  assert.ok(csv.includes(`"' =2+2","Index, ""daily"""`));
  assert.ok(csv.endsWith(',"",-25,1\r\n'));
});
test("export sampling and full-precision return values", () => {
  const csv = returnCSV(
    p,
    [{ from: p.start, to: p.end, entry: 100, exit: 125, change: 25 }],
    1,
    false,
  );
  assert.ok(
    csv.endsWith(
      '1,"non-overlapping","2025-01-01","2025-01-02",100,125,25\r\n',
    ),
  );
});
