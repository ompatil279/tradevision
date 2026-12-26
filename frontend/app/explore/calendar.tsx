import { useState } from "react";
import { monthlyReturns, type Candle } from "@/lib/explore";

const labels = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");

export function Calendar({ rows }: { rows: Candle[] }) {
  const data = monthlyReturns(rows);
  const [selection, select] = useState("");
  const years = [...new Set(rows.map(row => row.day.slice(0,4)))].reverse();
  const current = data.get(selection) ?? Array.from(data.values()).pop();
  if (!current) return null;
  return <section className="surface">
    <div className="eyebrow">PERFORMANCE / MONTHLY</div>
    <h2>Return calendar</h2>
    <p>Choose a cell to see its exact dates. Each return compares the last available closes in two consecutive months.</p>
    <div className="calendar" tabIndex={0} role="region" aria-label="Monthly return table">
      <table>
        <thead><tr><th>Year</th>{labels.map(m => <th key={m} scope="col">{m}</th>)}</tr></thead>
        <tbody>{years.map(year => <tr key={year}>
          <th scope="row">{year}</th>
          {labels.map((label, i) => {
            const key = year + "-" + String(i+1).padStart(2,"0");
            const item = data.get(key);
            if (!item) return <td key={key}>—</td>;
            const value = (item.change > 0 ? "+" : "") + item.change.toFixed(1) + "%";
            const color = item.change === 0 ? "124 142 168" : item.change > 0 ? "31 197 161" : "236 93 118";
            return <td key={key}><button
              aria-label={label + " " + year + " " + value}
              aria-pressed={item === current}
              style={{ background: "rgb(" + color + " / " + (0.12 + Math.min(0.45, Math.abs(item.change)/20)) + ")" }}
              onClick={() => select(key)}>{value}</button></td>;
          })}
        </tr>)}</tbody>
      </table>
    </div>
    <p role="status">{current.from} → {current.to} · <b className={current.change < 0 ? "down" : "up"}>
      {current.change > 0 ? "+" : ""}{current.change.toFixed(2)}%</b></p>
    <small>All loaded years. Dashes indicate missing comparisons. The latest month may be incomplete.</small>
  </section>;
}
