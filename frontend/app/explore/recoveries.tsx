import { downloadCSV, recoveryCSV, type Provenance } from "@/lib/risk-export";
import { useState } from "react";
import { declines } from "@/lib/recoveries";
import type { Candle } from "@/lib/explore";
import "./risk.css";

export function Recoveries({
  provenance,
  rows,
  zoom,
}: {
  provenance: Provenance;
  rows: Candle[];
  zoom: (start: string, end: string) => void;
}) {
  const [order, sort] = useState("Deepest");
  const episodes = declines(rows);
  const active = episodes.at(-1)?.recovered === null;
  const sorted = episodes
    .slice()
    .sort((a, b) =>
      order === "Longest"
        ? b.bars - a.bars
        : order === "Latest"
          ? b.peak.localeCompare(a.peak)
          : a.depth - b.depth,
    );
  return (
    <section className="surface risk-history">
      <div className="years">
        <h2>Drawdown recovery</h2>
        {episodes.length > 1 && (
          <select
            aria-label="Sort declines"
            value={order}
            onChange={(e) => sort(e.target.value)}
          >
            {["Deepest", "Longest", "Latest"].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        )}
      </div>
      {rows.length < 2 ? (
        <p>Choose at least two closes to measure a decline.</p>
      ) : !episodes.length ? (
        <p>No decline from a closing high in this period.</p>
      ) : (
        <>
          <p>
            {episodes.length - Number(active)} recovered ·{" "}
            {active ? "1 open at period end" : "None open"} · Showing up to five
            declines. Select a row to focus the price chart.
          </p>
          {sorted.slice(0, 5).map((d) => (
            <button
              className="risk-episode"
              key={d.peak}
              onClick={() =>
                zoom(d.peak, d.recovered ?? rows[rows.length - 1].day)
              }
            >
              <b className="down">{d.depth.toFixed(2)}%</b>
              <span>Peak {d.peak}</span>
              <span>Low {d.trough}</span>
              <span>
                {d.recovered ? "Recovered " + d.recovered : "Still open"}
              </span>
              <span>{d.bars} bars elapsed ↗</span>
            </button>
          ))}
          <small>
            Measured from a closing peak to its first retest or the last
            selected close. Missing sessions can hide a recovery.
          </small>
          <div style={{ marginTop: 12 }}>
            <button
              onClick={() =>
                downloadCSV(
                  "recoveries-" + provenance.end,
                  recoveryCSV(provenance, sorted),
                )
              }
            >
              Export declines
            </button>
          </div>
        </>
      )}
    </section>
  );
}
