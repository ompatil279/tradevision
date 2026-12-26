import test from "node:test";
import assert from "node:assert/strict";
import { exposure, stress } from "../frontend/lib/exposure.ts";
const positions = [
  {symbol:"A",sector:"Tech",qty:2,mark:50,stop:40},
  {symbol:"B",sector:"Tech",qty:5,mark:40,stop:45},
  {symbol:"C",sector:"",qty:1,mark:90,stop:80},
];
test("sector weights include cash in the denominator and count only downside", () => {
  const result = exposure(positions,1000,"Sector",30);
  assert.deepEqual(result[0], {name:"Tech", value:300, downside:20, names:["A","B"], weight:30, over:false});
  assert.equal(result[1].name, "Unclassified");
  assert.equal(exposure(positions,1000,"Sector",29)[0].over,true);
});
test("holding view avoids sector warnings and handles invalid equity", () => {
  assert.equal(exposure(positions,1000,"Holding",10)[0].over,false);
  assert.equal(exposure(positions,0,"Holding",10)[0].weight,null);
  assert.deepEqual(exposure([],1000,"Sector",30),[]);
});

test("a sector shock leaves cash and other sectors untouched, without filling stops", () => {
  const before = structuredClone(positions);
  const result = stress(positions, 1000,-20,"Tech");
  assert.equal(result.change,-60);
  assert.equal(result.after,940);
  assert.equal(result.impact,-6);
  assert.equal(result.atStop,2);
  assert.equal(result.entries[0].symbol,"B");
  assert.deepEqual(positions,before);
});
test("stress scenarios handle unchanged prices, gains, complete loss and invalid shocks", () => {
  assert.equal(stress(positions,1000,-100).after,610);
  assert.equal(stress(positions,1000,0).change,0);
  assert.equal(stress(positions,1000,10).change,39);
  assert.equal(stress([],0,2).impact,null);
  assert.throws(() => stress(positions,1000,-101));
});
