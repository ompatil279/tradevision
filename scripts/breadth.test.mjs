import test from "node:test";
import assert from "node:assert/strict";
import { breadth, trailingChange } from "../frontend/lib/breadth.ts";
test("ranks both sides without modifying the source or counting missing quotes", () => {
  const changes = [-1, 1, -3, 0, 2, NaN];
  const data = changes.map((change) => ({ change }));
  const market = breadth(data);
  assert.equal(market.total, 5);
  assert.deepEqual(
    market.advances.map((x) => x.change),
    [2, 1],
  );
  assert.deepEqual(
    market.declines.map((x) => x.change),
    [-3, -1],
  );
  assert.equal(market.flat.length, 1);
  assert.equal(breadth([]).total, 0);
  assert.deepEqual(
    data.map((x) => x.change),
    changes,
  );
});
test("trailing breadth measures complete close intervals only", () => {
  const rows = [100, 200, 150].map((close) => ({ close }));
  assert.equal(trailingChange(rows, 2), 50);
  assert.equal(trailingChange(rows, 1), -25);
  assert.equal(
    breadth([0, 3, 1.5].map((n) => ({ change: trailingChange(rows, n) })))
      .total,
    0,
  );
});
