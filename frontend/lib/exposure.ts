export type Holding = { symbol: string; sector: string; qty: number; mark: number; stop: number };

export function exposure(positions: Holding[], equity: number, group: "Sector" | "Holding", cap: number) {
  const groups = new Map<string,{ value: number; downside: number; names: string[] }>();
  for (const p of positions) {
    const key = group === "Holding" ? p.symbol : p.sector || "Unclassified";
    const item = groups.get(key) ?? { value: 0, downside: 0, names: [] };
    item.value += p.mark * p.qty;
    item.downside += Math.max(0, p.mark - p.stop) * p.qty;
    item.names.push(p.symbol);
    groups.set(key, item);
  }
  return Array.from(groups, ([name, item]) => {
    const weight = equity > 0 ? item.value * 100 / equity : null;
    const over = group === "Sector" && weight != null && weight > cap + 1e-8;
    return { ...item, name, weight, over };
  }).sort((a,b) => b.value - a.value);
}

export function stress(positions: Holding[], equity: number, shock: number, sector = "") {
  if (!Number.isFinite(shock) || shock < -100) throw Error("Invalid price change");
  const entries = positions.filter(p => !sector || (p.sector || "Unclassified") === sector)
    .map(p => {
      const mark = p.mark * (1 + shock / 100);
      return {
        symbol: p.symbol,
        before: p.mark,
        after: mark,
        change: p.mark * p.qty * shock / 100,
        atStop: mark <= p.stop,
      };
    }).sort((a,b) => Math.abs(b.change) - Math.abs(a.change));
  const change = entries.reduce((sum,row) => sum + row.change,0);
  return {
    entries, change, after: equity + change,
    impact: equity > 0 ? change / equity * 100 : null,
    atStop: entries.filter(row => row.atStop).length,
  };
}
