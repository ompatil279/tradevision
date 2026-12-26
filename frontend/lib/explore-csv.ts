import type { Candle } from "./explore";

function fields(line: string) {
  const values: string[] = [];
  let value = "", quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (c === '"') {
      if (quoted && line[i + 1] === '"') { value += '"'; i++; }
      else quoted = !quoted;
    } else if (!quoted && c === ",") {
      values.push(value.trim());
      value = "";
    } else value += c;
  }
  if (quoted) throw Error("Unclosed CSV quote");
  return [...values, value.trim()];
}

const months = "jan feb mar apr may jun jul aug sep oct nov dec".split(" ");
const ist = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Kolkata" });
function dateOf(raw: string) {
  const parts = /^(\d{1,2})[ -]([a-z]{3})[ -](\d{4})$/i.exec(raw);
  const month = parts ? months.indexOf(parts[2].toLowerCase()) + 1 : 0;
  const iso = parts ? [parts[3], String(month).padStart(2, "0"), parts[1].padStart(2, "0")].join("-") : raw;
  if (!/^\d{4}-\d\d-\d\d(?:[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d))?$/.test(iso))
    throw Error("Expected YYYY-MM-DD, 31 Dec 2025 or a timestamp with timezone");
  const day = iso.slice(0,10);
  const parsed = new Date(iso.replace(" ", "T"));
  if (!Number.isFinite(+parsed) || new Date(day).toISOString().slice(0,10) !== day || day < "1900-01-01")
    throw Error("Invalid session date");
  return iso.length === 10 ? day : ist.format(parsed);
}

function amount(raw: string) {
  if (!/^(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?$/.test(raw)) throw Error("Invalid price");
  const n = Number(raw.replaceAll(",", ""));
  if (!Number.isFinite(n) || n <= 0) throw Error("Expected a positive price");
  return n;
}

export function readPrices(files: string[], today: string) {
  const rows = new Map<string,Candle>();
  let name = "", duplicates = 0;
  for (const [file, text] of files.entries()) {
    const lines = text.trim().split(/\r?\n/);
    const keys = fields(lines[0]).map(v => v.toLowerCase());
    const column = (...options: string[]) => keys.findIndex(key => options.includes(key));
    const symbol = column("index name", "index", "symbol");
    const date = column("date", "observed_at");
    const prices = ["open","high","low","close"].map(k => column(k));
    if (date < 0 || prices.includes(-1) || lines.length < 2)
      throw Error("File " + (file + 1) + " needs Date or observed_at, Open, High, Low and Close with data.");
    if (symbol < 0 && files.length > 1) throw Error("Combining files requires an index or symbol column.");
    for (let i = 1; i < lines.length; i++) {
      if (!lines[i].trim()) continue;
      try {
        const values = fields(lines[i]);
        if (values.length !== keys.length) throw Error("Column count differs from the header");
        const label = symbol < 0 ? "Local series" : values[symbol].toUpperCase().replace(/\s+/g," ");
        if (!label || (name && label !== name)) throw Error("Select files for one named instrument");
        name = label;
        const day = dateOf(values[date]);
        if (day > today) throw Error("Future session");
        const [open,high,low,close] = prices.map(j => amount(values[j]));
        if (high < Math.max(open,close) || low > Math.min(open,close)) throw Error("Inconsistent high or low");
        const existing = rows.get(day);
        if (existing) {
          if (existing.open !== open || existing.high !== high || existing.low !== low || existing.close !== close)
            throw Error("Conflicting prices for " + day);
          duplicates++;
        }
        rows.set(day, { day, open, high, low, close });
        if (rows.size > 6000) throw Error("Select at most 6,000 unique dates");
      } catch (error) {
        throw Error("File " + (file + 1) + ", line " + (i + 1) + " · " + (error as Error).message);
      }
    }
  }
  if (!rows.size) throw Error("No price rows found");
  return { name, duplicates, rows: [...rows.values()].sort((a,b) => a.day.localeCompare(b.day)) };
}
