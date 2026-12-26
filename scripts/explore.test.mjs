import test from "node:test";
import assert from "node:assert/strict";
import { calendarDay, annualCoverage, periodRows, candleContext, monthlyReturns, describe } from "../frontend/lib/explore.ts";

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

test("prior levels exclude the selected bar and all future bars", () => {
  const rows = [...Array(20).fill(bars[0]), bars[1], bars[2]];
  assert.equal(candleContext(rows,19).support, null);
  const current = candleContext(rows,20);
  assert.equal(current.resistance,101);
  assert.equal(current.support,99);
  assert.ok(current.flags.includes("20-bar breakout"));
  assert.deepEqual(current, candleContext(rows.slice(0,21),20));
});
test("engulfing requires opposite body direction and complete coverage", () => {
  const down = {...bars[0],open:101,close:99};
  const up = {...bars[0],open:99,close:101};
  assert.ok(candleContext([down,up],1).flags.includes("Bullish engulfing"));
  assert.ok(candleContext([up,down],1).flags.includes("Bearish engulfing"));
  assert.deepEqual(candleContext([up,up],1).flags, []);
});

test("session windows include boundaries and handle open ranges", () => {
  assert.deepEqual(periodRows(bars, "", bars[1].day,bars[2].day),bars.slice(1,3));
  assert.deepEqual(periodRows(bars, "", "", bars[0].day),[bars[0]]);
  assert.deepEqual(periodRows(bars, "", bars[3].day, bars[0].day),[]);
  assert.deepEqual(periodRows(bars, "2026", "", ""),[]);
});
