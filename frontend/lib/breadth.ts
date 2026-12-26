export function breadth<T extends { change: number }>(quotes: T[]) {
  const advances = quotes.filter(q => q.change > 0).sort((a,b) => b.change - a.change);
  const declines = quotes.filter(q => q.change < 0).sort((a,b) => a.change - b.change);
  const flat = quotes.filter(q => q.change === 0);
  return { advances, declines, flat, total: advances.length + declines.length + flat.length };
}
