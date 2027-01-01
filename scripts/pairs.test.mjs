import test from "node:test";
import assert from "node:assert/strict";
import { compare, align } from "../frontend/lib/pairs.ts";
const quotes = (values) =>
  values.map((close, i) => ({ day: String(i), close }));
const near = (x, y) => assert.ok(Math.abs(x - y) < 1e-9);
test("match before computing returns, never forward fill", () => {
  const a = quotes([1, 2, 4, 8, 16]),
    b = quotes([5, 10, 20, 30, 20]).filter((_, i) => i !== 1);
  const v = compare(align(a, b), 5);
  assert.deepEqual(
    v.points.map((p) => p.day),
    ["0", "2", "3", "4"],
  );
  near(v.points[1].asset, 400);
  near(v.points[1].benchmark, 400);
  assert.equal(v.wins, 2);
});
test("beta uses benchmark variance and negative relationships retain sign", () => {
  const a = quotes([100, 80, 96, 96, 76.8, 92.16]),
    b = quotes([100, 110, 99, 99, 108.9, 98.01]);
  const v = compare(align(a, b), 5);
  near(v.beta, -2);
  near(v.correlation, -1);
  near(v.points[5].rolling, -1);
  assert.equal(v.points[4].rolling, null);
  near(compare(align(b, a), 5).beta, -0.5);
});
test("no invented values on sparse or zero variance inputs", () => {
  const a = quotes([1, 2, 3, 4]),
    b = quotes([1, 1, 1, 1]);
  assert.equal(compare(align(a, b), 5).beta, null);
  assert.equal(compare(align(b, a), 5).correlation, null);
  assert.equal(compare([], 20).correlation, null);
  assert.equal(compare(align(a, a).slice(1), 60).beta, null);
  assert.throws(() => compare([], 0));
});
test("rolling windows discard past outliers and ignore later closes", () => {
  const a = quotes([9, 1, 2, 3, 4, 5, 6, 7]),
    b = quotes([1, 1, 2, 3, 4, 5, 6, 90]);
  const v = compare(align(a, b), 5);
  near(v.points[6].rolling, 1);
  assert.ok(v.points[7].rolling < 0);
});
