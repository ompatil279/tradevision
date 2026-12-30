import test from "node:test";
import assert from "node:assert/strict";
import { outcomes, distribution } from "../frontend/lib/holding.ts";
const rows = [100, 200, 50, 100, 100, 100].map((close, i) => ({
  close,
  day: String(i),
}));
test("matched dates and no partial tail in non-overlapping returns", () => {
  const v = outcomes(rows, 2, false);
  assert.deepEqual(
    v.map((x) => [x.from, x.to, x.change]),
    [
      ["0", "2", -50],
      ["2", "4", 100],
    ],
  );
  assert.equal(outcomes(rows, 2, true).length, 4);
  assert.equal(distribution(v).median, 25);
  assert.equal(distribution(v).worst.from, "0");
});
test("flat closes are neutral and missing windows remain unavailable", () => {
  const s = distribution(outcomes(rows, 1, true));
  assert.equal(s.median, 0);
  assert.equal(s.positive, 40);
  assert.equal(distribution(outcomes(rows, 6, true)), null);
  for (const h of [0, -1, 0.5, NaN])
    assert.throws(() => outcomes(rows, h, false), RangeError);
});
