import { example, parseChain, optionTotals } from "../frontend/lib/options.ts";
import assert from "node:assert/strict";
import test from "node:test";

test("keeps expiries separate and computes ratios from totals", () => {
  const {expiries} = parseChain(example);
  assert.equal(expiries.size,2);
  const rows = expiries.get("2025-02-27");
  assert.deepEqual(optionTotals(rows,false),{calls:640, puts:480,ratio:0.75});
  assert.deepEqual(optionTotals(rows,true),{calls:111, puts:67,ratio:67/111});
  assert.equal(optionTotals([{calls:0,puts:10}],false).ratio,null);
});

test("rejects mixed snapshots, unknown counts and duplicate strikes", () => {
  assert.throws(() => parseChain(example.replace("DEMO","OTHER")),/single symbol/);
  assert.throws(() => parseChain(example.replace("01-06","01-05")),/single symbol/);
  assert.throws(() => parseChain(example.replace("900,120","950,120")),/Repeated/);
  assert.throws(() => parseChain(example.replace("120,580",",580")),/integer/);
  assert.throws(() => parseChain(example.replace("01-30","01-01")),/expiry/);
});
