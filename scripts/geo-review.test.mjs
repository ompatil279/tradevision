import test from "node:test";
import assert from "node:assert/strict";
import { eventReview } from "../frontend/lib/geo-review.ts";

const base = {
  title: "Trade policy", source: "Daily", at: "2026-01-01T00:00:00Z",
  severity: 4, disputed: true, countries: ["India"], companies: [], stocks: ["ABC"],
  sectors: ["Energy"], commodities: ["Oil"], channel: "Freight costs", phase: "Update",
};
const recent = { ...base, at: "2026-01-02T00:00:00Z", severity: 2, disputed: false };
test("combine sector, ticker and location with severity and disputed flags", () => {
  const list = [recent,base];
  assert.deepEqual(eventReview(list," INDIA  abc energy ",4,true,"Severity"),[base]);
  assert.deepEqual(eventReview(list,"freight oil",5,false,"Latest"),[]);
  assert.deepEqual(eventReview(list,"",1,true,"Latest"),[base]);
});
test("sort by severity then recency without changing original event order", () => {
  const same = { ...recent, severity: 4 };
  const list = [base, recent, same];
  assert.deepEqual(eventReview(list,"",1,false,"Severity"), [same,base,recent]);
  assert.equal(eventReview(list,"",1,false,"Latest")[0],recent);
  assert.equal(list[0],base);
});
