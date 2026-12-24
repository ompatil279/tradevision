export type JournalNote = { text: string; order?: number | null; at: string };
type Link = { id: number; symbol: string };

export function reviewNotes(
  notes: JournalNote[],
  orders: Link[],
  query: string,
  scope: string,
) {
  const symbols = new Map(orders.map(o => [o.id, o.symbol]));
  const term = query.trim().toLowerCase();
  return notes.map(note => ({
    ...note,
    symbol: note.order == null ? "" : symbols.get(note.order) ?? "",
  })).filter(note => {
    if (scope === "linked" && note.order == null) return false;
    if (scope === "general" && note.order != null) return false;
    return !term || note.text.toLowerCase().includes(term)
      || note.symbol.toLowerCase().includes(term)
      || (note.order != null && ["#" + note.order, String(note.order)].includes(term));
  }).reverse();
}
