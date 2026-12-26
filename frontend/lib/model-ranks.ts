export const measures = {
  accuracy: "Accuracy", f1: "Macro F1", brier: "Brier score", mae: "MAE", rmse: "RMSE",
};
export type Measure = keyof typeof measures;
type Scores = { n: number } & Partial<Record<Measure, number | null>>;

export function rankModels(scores: Record<string, Scores>, metric: Measure, minimum: number) {
  const higher = metric === "accuracy" || metric === "f1";
  const entries = Object.entries(scores).flatMap(([name, row]) => {
    const value = row[metric];
    if (value == null || !Number.isFinite(value) || !(row.n >= Math.max(1,minimum))) return [];
    return [{ name, n: row.n, value }];
  });
  entries.sort((a,b) => (higher ? b.value - a.value : a.value - b.value) || a.name.localeCompare(b.name));
  let rank = 0;
  return entries.map((item, i) => {
    if (!i || item.value !== entries[i - 1].value) rank = i + 1;
    return { ...item, rank };
  });
}
