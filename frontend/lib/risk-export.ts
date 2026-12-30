import type { Decline } from "./recoveries";
import type { outcomes } from "./holding";

function csv(rows: (string | number | null)[][]) {
  return (
    rows
      .map((row) =>
        row
          .map((v) => {
            if (typeof v === "number") return String(v);
            const text = v ?? "";
            const safe = /^[\s\u0000-\u001f]*[=+@-]/.test(text)
              ? "'" + text
              : text;
            return '"' + safe.replaceAll('"', '""') + '"';
          })
          .join(","),
      )
      .join("\r\n") + "\r\n"
  );
}

export type Provenance = {
  title: string;
  source: string;
  currency: string;
  start: string;
  end: string;
};
const headers = ["series", "source", "currency", "window_start", "window_end"];
const context = (p: Provenance) => [
  p.title,
  p.source,
  p.currency,
  p.start,
  p.end,
];

export function recoveryCSV(p: Provenance, items: Decline[]) {
  return csv([
    [...headers, "peak", "trough", "recovered", "depth_pct", "elapsed_bars"],
    ...items.map((v) => [
      ...context(p),
      v.peak,
      v.trough,
      v.recovered,
      v.depth,
      v.bars,
    ]),
  ]);
}
export function returnCSV(
  p: Provenance,
  items: ReturnType<typeof outcomes>,
  horizon: number,
  rolling: boolean,
) {
  return csv([
    [
      ...headers,
      "horizon_bars",
      "sampling",
      "from",
      "to",
      "entry_close",
      "exit_close",
      "return_pct",
    ],
    ...items.map((v) => [
      ...context(p),
      horizon,
      rolling ? "rolling" : "non-overlapping",
      v.from,
      v.to,
      v.entry,
      v.exit,
      v.change,
    ]),
  ]);
}
export function downloadCSV(name: string, content: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([content], { type: "text/csv;charset=utf-8" }),
  );
  a.download = name + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
