export type Release = {
  key: string;
  source: string;
  time: string;
  scheduled: boolean;
  revision?: boolean;
  period?: string;
  value: number | null;
  timing?: string;
};
export type ReleaseReport = {
  series: { key: string; name: string; unit: string }[];
  cutoff: string;
  demo: boolean;
  calendar: Release[];
};

export const zones = {
  "India": "Asia/Kolkata",
  "New York": "America/New_York",
  "London": "Europe/London",
  "Tokyo": "Asia/Tokyo",
  "UTC": "UTC",
};

export function releaseType(item: Release) {
  return item.scheduled ? "Scheduled" : item.revision ? "Revision" : "Released";
}

export function releaseClock(iso: string, zone: string) {
  const time = new Date(iso);
  return {
    day: new Intl.DateTimeFormat("sv-SE", { timeZone: zone }).format(time),
    clock: new Intl.DateTimeFormat("en-GB", {
      timeZone: zone, hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZoneName: "shortOffset",
    }).format(time),
  };
}

export function releaseRows(report: ReleaseReport, query: string, type: string, zone: string) {
  const labels = new Map(report.series.map(item => [item.key, item]));
  const words = query.toLowerCase().trim().split(/\s+/);
  return report.calendar.flatMap(item => {
    const status = releaseType(item);
    if (type !== "All" && status !== type) return [];
    const series = labels.get(item.key);
    const text = [item.key,series?.name,item.source].join(" ").toLowerCase();
    if (!words.every(word => text.includes(word))) return [];
    return [{...item, status, name: series?.name ?? item.key, unit: series?.unit ?? "",
      ...releaseClock(item.time,zone)}];
  }).sort((a,b) => {
    if (a.scheduled !== b.scheduled) return a.scheduled ? -1 : 1;
    const delta = Date.parse(a.time) - Date.parse(b.time);
    return a.scheduled ? delta : -delta;
  });
}

function icalTime(timestamp: string) {
  return new Date(timestamp).toISOString().slice(0,19).replace(/[-:]/g,"") + "Z";
}

function icalText(value: string) {
  return value.replace(/[\u0000-\u001f\u007f]/g," ").replace(/[\\,;]/g, c => "\\" + c);
}

// Fold at UTF-8 character boundaries, including the continuation space.
function fold(line: string) {
  let part = "", size = 0;
  const output: string[] = [];
  const encoder = new TextEncoder();
  for (const char of line) {
    const bytes = encoder.encode(char).length;
    if (size + bytes > 75) {
      output.push(part);
      part = " ";
      size = 1;
    }
    part += char;
    size += bytes;
  }
  output.push(part);
  return output.join("\r\n");
}

export function scheduleFile(report: ReleaseReport, query: string, type: string) {
  if (report.demo) return null;
  const items = releaseRows(report,query,type,"UTC").filter(row =>
    row.scheduled && Date.parse(row.time) > Date.parse(report.cutoff));
  if (!items.length) return null;
  const lines = ["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//TradeVision//Release Calendar//EN"];
  const ids = new Set<string>();
  for (const row of items) {
    const start = icalTime(row.time);
    const uid = [row.key,row.source,start].map(v => encodeURIComponent(v)).join("/") + "@tradevision.local";
    if (ids.has(uid)) continue;
    ids.add(uid);
    lines.push("BEGIN:VEVENT", "UID:" + uid, "DTSTAMP:" + icalTime(report.cutoff),
      "DTSTART:" + start, "SUMMARY:" + icalText(row.name),
      "DESCRIPTION:" + icalText(row.source + " · " + row.key + " · Schedule known at " + report.cutoff),
      "TRANSP:TRANSPARENT","END:VEVENT");
  }
  lines.push("END:VCALENDAR");
  return { count: ids.size, text: lines.map(fold).join("\r\n") + "\r\n" };
}
