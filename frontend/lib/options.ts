export type Strike = {
  strike: number; calls: number; puts: number; callVolume: number; putVolume: number;
};
export type Chain = {
  symbol: string; day: string; expiries: Map<string, Strike[]>;
};

const header = "symbol,as_of,expiry,strike,call_oi,put_oi,call_volume,put_volume";
export const example = [
  header,
  "DEMO,2025-01-06,2025-01-30,900,120,580,45,90",
  "DEMO,2025-01-06,2025-01-30,950,300,920,88,140",
  "DEMO,2025-01-06,2025-01-30,1000,690,730,320,280",
  "DEMO,2025-01-06,2025-01-30,1050,810,360,135,98",
  "DEMO,2025-01-06,2025-01-30,1100,550,150,75,49",
  "DEMO,2025-01-06,2025-02-27,950,90,170,19,21",
  "DEMO,2025-01-06,2025-02-27,1000,230,190,40,35",
  "DEMO,2025-01-06,2025-02-27,1050,320,120,52,11",
].join("\n");

function validDate(value: string) {
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(Date.parse(value))
    && new Date(value).toISOString().slice(0,10) === value;
}

function contracts(value: string) {
  return /^\d+$/.test(value) && Number.isSafeInteger(Number(value)) && Number(value) <= 1e12;
}

export function parseChain(text: string): Chain {
  const lines = text.trim().split(/\r?\n/);
  if (lines[0].toLowerCase().split(",").map(v => v.trim()).join(",") !== header)
    throw Error("Use the example header and column order. Enter numbers without thousands separators.");
  let symbol = "", day = "";
  const expiries = new Map<string,Strike[]>();
  const keys = new Set<string>();
  for (let i = 1; i < lines.length; i++) {
    if (!lines[i].trim()) continue;
    const [name, date, expiry, rawStrike, ...counts] = lines[i].split(",").map(v => v.trim());
    const line = "Line " + (i + 1) + " · ";
    if (!name || name.length > 64 || counts.length !== 4 || !counts.every(contracts))
      throw Error(line + "Expected a symbol and four nonnegative integer contract counts.");
    if (!validDate(date) || !validDate(expiry) || date > expiry)
      throw Error(line + "Dates must be YYYY-MM-DD with expiry on or after the observation.");
    if (symbol && (name !== symbol || date !== day))
      throw Error(line + "Use a single symbol and observation date per file.");
    symbol = name;
    day = date;
    const strike = Number(rawStrike);
    if (!/^\d+(?:\.\d{1,6})?$/.test(rawStrike) || strike <= 0 || strike > 1e9)
      throw Error(line + "Invalid strike price.");
    const key = expiry + "/" + strike;
    if (keys.has(key)) throw Error(line + "Repeated strike for this expiry.");
    keys.add(key);
    if (keys.size > 5000) throw Error("Use up to 5,000 rows per file.");
    const [calls,puts,callVolume,putVolume] = counts.map(Number);
    const group = expiries.get(expiry) ?? [];
    group.push({strike,calls,puts,callVolume,putVolume});
    expiries.set(expiry,group);
  }
  if (!expiries.size) throw Error("No option rows found.");
  for (const group of expiries.values()) group.sort((a,b) => a.strike - b.strike);
  return {symbol,day,expiries};
}

export function optionTotals(rows: Strike[], volume: boolean) {
  const calls = rows.reduce((sum,row) => sum + (volume ? row.callVolume : row.calls),0);
  const puts = rows.reduce((sum,row) => sum + (volume ? row.putVolume : row.puts),0);
  return { calls, puts, ratio: calls ? puts / calls : null };
}

export function compareChain(current: Chain, prior: Chain, expiry: string, volume: boolean) {
  if (prior.symbol !== current.symbol || prior.day >= current.day)
    throw Error("Choose an earlier date for the same symbol.");
  const old = prior.expiries.get(expiry);
  const latest = current.expiries.get(expiry);
  if (!old || !latest) return null;
  const before = new Map(old.map(row => [row.strike, row]));
  const after = new Map(latest.map(row => [row.strike, row]));
  const strikes = [...new Set([...before.keys(),...after.keys()])].sort((a,b) => a - b);
  const rows = strikes.map(strike => {
    const a = before.get(strike), b = after.get(strike);
    if (!a || !b) return { strike, status: !a ? "Current only" : "Earlier only", calls: null, puts: null };
    return {
      strike, status: "Matched",
      calls: volume ? b.callVolume - a.callVolume : b.calls - a.calls,
      puts: volume ? b.putVolume - a.putVolume : b.puts - a.puts,
    };
  });
  const paired = rows.filter(row => row.calls !== null);
  return {
    rows, matched: paired.length,
    calls: paired.reduce((sum,row) => sum + (row.calls ?? 0),0),
    puts: paired.reduce((sum,row) => sum + (row.puts ?? 0),0),
  };
}
