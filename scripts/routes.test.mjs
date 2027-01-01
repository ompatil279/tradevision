import { findPages } from "../frontend/lib/routes.ts";
import assert from "node:assert/strict";
import test from "node:test";

test("empty finder offers the five standalone tools", () => {
  assert.deepEqual(findPages("  ").map(v => v.href),["/explore","/compare","/options","/flows","/data"]);
});

test("research search handles mixed case, aliases and terms in any order", () => {
  assert.equal(findPages(" DII   fii ")[0].href,"/flows");
  assert.equal(findPages("pcr")[0].href,"/options");
  assert.equal(findPages("portfolio stress")[0].href,"/portfolio");
  assert.equal(findPages("news")[0].href,"/news");
  assert.deepEqual(findPages("sbIN"),[]);
});
