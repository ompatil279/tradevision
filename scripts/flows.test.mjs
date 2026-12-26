import { parseFlows, flowSummary } from "../frontend/lib/flows.ts";
import assert from "node:assert/strict";
import test from "node:test";

const header = "date,fii_net,dii_net\n";
test("gross activity agrees with signed net activity down to 0.01 crore", () => {
  const rows = parseFlows("date,fii_buy,fii_sell,dii_buy,dii_sell\n2025-01-02,1.1,1.23,1.2,0.5");
  assert.deepEqual(rows,parseFlows(header+"2025-01-02,-0.13,+0.70"));
  assert.deepEqual(flowSummary(rows),{fii:-13,dii:70,combined:57,opposed:1});
});
test("sorts sessions and separates zero balances from opposite flows", () => {
  const rows = parseFlows(header+"2025-02-01,1,0\n2025-01-31,0,-1");
  assert.equal(rows[0].day,"2025-01-31");
  assert.deepEqual(flowSummary(rows),{fii:100,dii:-100,combined:0,opposed:0});
});
test("rejects duplicate days, invalid dates, blank values and negative gross amounts", () => {
  assert.throws(()=>parseFlows(header+"2025-01-01,2,3\n2025-01-01,2,3"),/Duplicate/);
  assert.throws(()=>parseFlows(header+"2025-02-29,2,3"),/date/);
  assert.throws(()=>parseFlows(header+"2025-01-01,,3"),/amounts/);
  assert.throws(()=>parseFlows("date,fii_buy,fii_sell,dii_buy,dii_sell\n2025-01-01,-1,0,0,0"),/nonnegative/);
});
