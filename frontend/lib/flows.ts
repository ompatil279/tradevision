export type Flow = { day: string; fii: number; dii: number };
const net = "date,fii_net,dii_net";
const gross = "date,fii_buy,fii_sell,dii_buy,dii_sell";
export const flowExample = [
  net, "2025-01-27,-840,1310", "2025-01-28,620,845", "2025-01-29,1400,-360",
  "2025-01-30,-510,960", "2025-01-31,2180,1420", "2025-02-03,-1220,760",
  "2025-02-04,-325,200", "2025-02-05,910,450", "2025-02-06,1450,-825",
  "2025-02-07,-385,-210",
].join("\n");

// Keep values in hundredths of a crore until display, including across rollups.
export function parseFlows(text: string): Flow[] {
  const [header,...lines] = text.trim().split(/\r?\n/);
  const columns = header.toLowerCase().split(",").map(key => key.trim()).join(",");
  if (columns !== net && columns !== gross) throw Error("Use the net or buy/sell header shown below.");
  const seen = new Set<string>();
  const rows: Flow[] = [];
  for (const [i,line] of lines.entries()) {
    if (!line.trim()) continue;
    const [day,...values] = line.split(",").map(value => value.trim());
    const prefix = "Line " + (i + 2) + " · ";
    if (!/^\d{4}-\d\d-\d\d$/.test(day) || !Number.isFinite(Date.parse(day)) ||
        new Date(day).toISOString().slice(0,10) !== day) throw Error(prefix + "Invalid date.");
    if (seen.has(day)) throw Error(prefix + "Duplicate date " + day);
    seen.add(day);
    if (values.length !== (columns === net ? 2 : 4)) throw Error(prefix + "Check the column count.");
    const amounts = values.map(value => {
      if (!/^[+-]?\d{1,9}(?:\.\d{1,2})?$/.test(value)) throw Error(prefix + "Enter amounts with up to two decimals and no commas.");
      const amount = Math.round(Number(value) * 100);
      if (columns === gross && amount < 0) throw Error(prefix + "Buy and sell amounts must be nonnegative.");
      return amount;
    });
    const [a,b,c,d] = amounts;
    rows.push(columns === net ? {day, fii:a, dii:b} : {day, fii:a-b, dii:c-d});
    if (rows.length > 6000) throw Error("Select up to 6,000 sessions.");
  }
  if (!rows.length) throw Error("The file has no sessions.");
  return rows.sort((a,b) => a.day.localeCompare(b.day));
}

export function flowSummary(rows: Flow[]) {
  let fii = 0, dii = 0, opposed = 0;
  for (const row of rows) {
    fii += row.fii;
    dii += row.dii;
    if ((row.fii > 0 && row.dii < 0) || (row.fii < 0 && row.dii > 0)) opposed++;
  }
  return { fii, dii, combined: fii + dii, opposed };
}

export function monthlyFlows(rows: Flow[]) {
  const months = new Map<string, Flow[]>();
  for (const row of rows) {
    const key = row.day.slice(0,7);
    const group = months.get(key) ?? [];
    group.push(row);
    months.set(key,group);
  }
  return Array.from(months, ([month, group]) => ({
    month, sessions: group.length, ...flowSummary(group),
  })).reverse();
}

export function streak(rows: Flow[], key: "fii" | "dii") {
  const sign = Math.sign(rows.at(-1)?.[key] ?? 0);
  let length = 0;
  for (let i = rows.length - 1; i >= 0 && Math.sign(rows[i][key]) === sign; i--) length++;
  return { length, direction: sign === 0 ? "flat" : sign > 0 ? "buying" : "selling" };
}
