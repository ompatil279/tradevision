import test from "node:test";
import assert from "node:assert/strict";
import { scheduleFile, releaseRows, releaseClock, zones } from "../frontend/lib/releases.ts";

const event = {key:"REPO", source:"RBI", scheduled:false, value:0, time:"2025-01-01T19:00:00Z"};
const report = {
  calendar:[event,{...event,revision:true,time:"2025-01-02T00:00:00Z"},
    {...event,scheduled:true,time:"2025-01-04T00:00:00Z",value:null},
    {...event,scheduled:true,time:"2025-01-03T00:00:00Z",value:null}],
  series:[{key:"REPO",name:"Policy rate",unit:"%"}],
};
test("clock uses the calendar day of the selected zone across midnight and DST", () => {
  assert.equal(releaseClock(event.time,zones.India).day,"2025-01-02");
  assert.match(releaseClock(event.time,zones["New York"]).clock,/^14:00/);
  assert.match(releaseClock("2025-07-01T19:00:00Z",zones["New York"]).clock,/^15:00/);
});
test("upcoming first, recent releases descending, revision and source filters", () => {
  const rows = releaseRows(report,"","All","UTC");
  assert.deepEqual(rows.map(r => r.day),["2025-01-03","2025-01-04","2025-01-02","2025-01-01"]);
  assert.equal(releaseRows(report,"rbi poliCY","Revision","UTC").length,1);
  assert.equal(releaseRows(report,"repo","Released","UTC")[0].value,0);
  assert.equal(releaseRows(report,"unknown","All","UTC").length,0);
});

test("calendar download includes matching announcements in UTC, never releases or simulations", () => {
  const stored = {...report, demo:false, cutoff:"2025-01-02T08:45:00+05:30"};
  const result = scheduleFile(stored,"policy","All");
  assert.equal(result.count,2);
  assert.equal(result.text.match(/BEGIN:VEVENT/g).length,2);
  assert.ok(result.text.includes("DTSTART:20250103T000000Z\r\n"));
  assert.ok(result.text.includes("DTSTAMP:20250102T031500Z\r\n"));
  assert.equal(scheduleFile(stored,"","Revision"),null);
  assert.equal(scheduleFile({...stored,demo:true},"","All"),null);
  assert.equal(scheduleFile(stored,"nonexistent","All"),null);
});
test("calendar output handles untrusted text, duplicate events and long Unicode fields", () => {
  const row = {...report.calendar[2],source:"A, B;\r\nBEGIN:VALARM"+"₹".repeat(100)};
  const result = scheduleFile({...report,demo:false,calendar:[row,row],cutoff:event.time},"","Scheduled");
  assert.equal(result.count,1);
  assert.ok(!result.text.includes("\r\nBEGIN:VALARM"));
  assert.ok(result.text.includes("A\\, B\\;"));
  assert.ok(result.text.split("\r\n").every(line => Buffer.byteLength(line) <= 75));
});
