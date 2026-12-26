import { coverageSummary, recentReports, compareReports } from "../frontend/lib/news-review.ts";
import assert from "node:assert/strict";
import test from "node:test";

const asOf = "2026-01-02T00:00:00Z";
const row = { observed_at: asOf, source: "A", cluster: 7, conflicts: [9], sentiment: "Positive" };
const reports = [
  row,
  { ...row, observed_at: "2026-01-01T05:30:00+05:30", source: "B" },
  { ...row, cluster: 8, conflicts: [], sentiment: "Uncertain" },
];

test("news windows end at the stored cutoff and exclude future or expired reports", () => {
  const data = reports.concat({ ...row, observed_at: "2026-01-02T00:00:01Z" });
  assert.deepEqual(recentReports(data, asOf, 24, "Positive"), [row]);
  assert.deepEqual(recentReports(data, asOf, 48, ""), reports);
});

test("coverage counts repeated reports once per event and conflict cluster", () => {
  assert.deepEqual(coverageSummary(reports).map(pair => pair[1]), [3,2,2,1]);
  assert.deepEqual(coverageSummary([]).map(pair => pair[1]), [0,0,0,0]);
});

test("pair review checks flags in both directions and preserves zero asset scores", () => {
  const first = {...row, id: 5, assets: { X: 0, Y: 1 }};
  const second = {...row, id: 9, conflicts: [], assets: { X: -0.7, Z: 1 }};
  assert.deepEqual(compareReports(second,first), {
    sameEvent: true, samePublisher: true, flagged: true,
    shared: [{ name:"X", first:-0.7, second:0 }],
  });
  assert.equal(compareReports(first,{...second, id:10}).flagged,false);
});
