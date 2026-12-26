import { example, parseChain, optionTotals, compareChain } from "../frontend/lib/options.ts";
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

test("comparison excludes unpaired strikes from totals and separates volume from OI", () => {
  const now = parseChain(example);
  const old = parseChain(example.replaceAll("01-06","01-03")
    .replace("900,120","850,120").replace("300,920,88,140","250,940,89,137"));
  const diff = compareChain(now,old,"2025-01-30",false);
  assert.equal(diff.matched,4);
  assert.equal(diff.rows[0].status,"Earlier only");
  assert.equal(diff.rows[1].status,"Current only");
  assert.equal(diff.rows[1].puts,null);
  assert.deepEqual([diff.calls,diff.puts],[50,-20]);
  const volume = compareChain(now,old,"2025-01-30",true);
  assert.deepEqual([volume.calls,volume.puts],[-1,3]);
  assert.equal(compareChain(now,old,"2025-02-01",false),null);
  assert.throws(() => compareChain(now,now,"2025-01-30",true), /earlier/);
  assert.throws(() => compareChain(now,{...old,symbol:"OTHER"},"2025-01-30",true), /same symbol/);
});
