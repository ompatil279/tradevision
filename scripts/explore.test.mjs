import test from "node:test";
import assert from "node:assert/strict";
import { calendarDay, annualCoverage, monthlyReturns, describe } from "../frontend/lib/explore.ts";

const bars = [100, 120, 90, 110].map((close, i) => ({
  open: close, close, high: close + 1, low: close - 1, day: "2025-01-0" + (i + 1),
}));
test("coverage includes missing years without fabricating prices", () => {
  assert.deepEqual(annualCoverage(bars, "2026-12-26"), [
    {year: "2025", count: 4}, {year: "2026", count: 0},
  ]);
  assert.equal(calendarDay("2025-12-31T18:30:00Z","Asia/Kolkata"), "2026-01-01");
});
test("drawdown measures a peak followed by a trough", () => {
  assert.equal(describe(bars).drawdown, -25);
  assert.equal(describe(bars).high, 121);
  assert.equal(describe(bars.slice(0, 1)).change, null);
  assert.equal(describe([]), null);
});

test("monthly changes use prior month end across years and skip gaps", () => {
  const map = monthlyReturns(["2025-12-30", "2025-12-31", "2026-01-01", "2026-03-01"]
    .map((day,i) => ({...bars[i], day})));
  assert.equal(map.size, 1);
  assert.deepEqual(map.get("2026-01"), {from:"2025-12-31", to:"2026-01-01", change:-25});
});
