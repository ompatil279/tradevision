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
