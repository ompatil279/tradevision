"use client";
import { useState } from "react";
import { CalendarDays } from "lucide-react";
import { Empty, Panel } from "./common";
import { releaseClock, releaseRows, zones, type ReleaseReport } from "@/lib/releases";
import "./release-calendar.css";

export function ReleaseCalendar({ report }: { report: ReleaseReport }) {
  const [zone,setZone] = useState<string>(zones.India);
  const [type,setType] = useState("All");
  const [query,search] = useState("");
  const rows = releaseRows(report,query,type,zone);
  const cutoff = releaseClock(report.cutoff,zone);
  const counts = report.calendar.filter(e => e.scheduled).length;
  return <Panel title="Macroeconomic calendar" icon={<CalendarDays />} className="releaseDesk"
    action={<span className="badge">{report.demo ? "Simulated calendar" : "Stored calendar"}</span>}>
    <div className="releaseIntro">
      <div><b>{counts}</b> scheduled <span>·</span> <b>{report.calendar.length-counts}</b> releases and revisions</div>
      <small>Report cutoff · {cutoff.day} {cutoff.clock}</small>
    </div>
    <div className="releaseTools">
      <label>Find an announcement
        <input type="search" placeholder="Indicator or source" value={query} onChange={e => search(e.target.value)} />
      </label>
      <label>Event type
        <select value={type} onChange={e => setType(e.target.value)}>
          {["All","Scheduled","Released","Revision"].map(v => <option key={v}>{v}</option>)}
        </select>
      </label>
      <label>Time zone
        <select value={zone} onChange={e => setZone(e.target.value)}>
          {Object.entries(zones).map(([name,id]) => <option key={id} value={id}>{name}</option>)}
        </select>
      </label>
    </div>
    <div className="row wrap">
      <span role="status">{rows.length} matching</span>
      <button className="more end" onClick={() => { search(""); setType("All"); }}>Clear filters</button>
    </div>
    {!rows.length && <Empty>{report.calendar.length ? "No matching announcements." : "No releases or announced dates loaded."}</Empty>}
    {rows.map((row,i) => <div className="releaseRow" key={[row.key,row.source,row.time,i].join("/")}>
      <time dateTime={row.time}>
        <b>{row.day}</b>
        <small>{row.clock}</small>
        {!row.scheduled && row.timing === "retrieved" && <small>Retrieval time</small>}
        {!row.scheduled && row.timing === "vintage-day" && <small>Vintage bound</small>}
      </time>
      <div>
        <b>{row.name}</b>
        <small>{row.source} · {row.key}{row.period && " · Period " + row.period.slice(0,10)}</small>
      </div>
      <div>
        <span className={row.scheduled ? "blue" : row.revision ? "amber" : "muted"}>{row.status}</span>
        {row.value != null && <strong>{row.value.toLocaleString("en-IN",{maximumFractionDigits:6})} {row.unit}</strong>}
      </div>
    </div>)}
    <small>Up to 10 scheduled items in the 30 days after the cutoff and 12 recent releases. Retrieval and vintage bounds may be later than publication. The reference period stays in its original date format.</small>
  </Panel>;
}
