import { rankModels } from "../frontend/lib/model-ranks.ts";
import test from "node:test";
import assert from "node:assert/strict";
const data = {
  model: {accuracy:0.7, brier:0.15, n:100},
  baseline: {accuracy:0.7, brier:0.08, n:100},
  other: {accuracy:0.6, brier:null, n:100},
  tiny: {accuracy:1, brier:0, n:2},
  absent: {accuracy:NaN, n:100},
};
test("ranks ties equally and respects sample floor", () => {
  assert.deepEqual(rankModels(data,"accuracy",50).map(r => r.rank),[1,1,3]);
  assert.equal(rankModels(data,"accuracy",1)[0].name,"tiny");
});
test("lower errors rank first and null errors stay unranked", () => {
  assert.deepEqual(rankModels(data,"brier",3).map(r => r.name),["baseline","model"]);
  assert.deepEqual(rankModels(data,"mae",1),[]);
});
