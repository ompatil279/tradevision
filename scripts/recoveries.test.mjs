import test from "node:test";
import assert from "node:assert/strict";
import { declines } from "../frontend/lib/recoveries.ts";
import { describe } from "../frontend/lib/explore.ts";

const bars = (...prices) =>
  prices.map((close, i) => ({
    day: String(i),
    close,
    high: close,
    low: close,
  }));
test("equal highs reset the clock and a retest closes the decline", () => {
  const rows = bars(100, 100, 75, 80, 100, 90);
  const [first, last] = declines(rows);
  assert.deepEqual(first, {
    peak: "1",
    trough: "2",
    recovered: "4",
    bars: 3,
    depth: -25,
  });
  assert.equal(first.depth, describe(rows).drawdown);
  assert.equal(last.recovered, null);
  assert.equal(last.bars, 1);
  assert.equal(declines(rows.slice(0, 4))[0].recovered, null);
});
test("a partial rebound never starts a second decline", () => {
  assert.equal(declines(bars(10, 8, 9, 7, 11)).length, 1);
  assert.equal(declines(bars(10, 8, 9, 7, 11))[0].trough, "3");
  for (const rows of [[], bars(1), bars(1, 1, 2)])
    assert.deepEqual(declines(rows), []);
});
