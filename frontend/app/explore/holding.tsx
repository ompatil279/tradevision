import { downloadCSV, returnCSV, type Provenance } from "@/lib/risk-export";
import { useState } from "react";
import { outcomes, distribution } from "@/lib/holding";
import type { Candle } from "@/lib/explore";
const pct = (v: number) => (v > 0 ? "+" : "") + v.toFixed(2) + "%";

export function Holding({
  rows,
  provenance,
}: {
  rows: Candle[];
  provenance: Provenance;
}) {
  const [horizon, set] = useState(1),
    [overlap, toggle] = useState(true);
  const windows = outcomes(rows, horizon, overlap),
    stats = distribution(windows);
  return (
    <section className="surface">
      <div className="eyebrow">HISTORICAL / CLOSE TO CLOSE</div>
      <h2>Holding period returns</h2>
      <div className="years">
        <div className="holding-actions">
          {[1, 5, 21, 63, 252].map((h) => (
            <button key={h} aria-pressed={h === horizon} onClick={() => set(h)}>
              {h} {h === 1 ? "bar" : "bars"}
            </button>
          ))}
        </div>
        <select
          aria-label="Return sampling"
          value={overlap ? "rolling" : "separate"}
          onChange={(e) => toggle(e.target.value === "rolling")}
        >
          <option value="rolling">Rolling windows</option>
          <option value="separate">Non-overlapping</option>
        </select>
      </div>
      {!stats ? (
        <p role="status">
          Choose at least {horizon + 1} closes for this holding period.
        </p>
      ) : (
        <>
          <div className="readings">
            <div>
              Complete windows<b>{windows.length}</b>
            </div>
            <div>
              Median return<b>{pct(stats.median)}</b>
            </div>
            <div>
              Positive windows<b>{stats.positive.toFixed(1)}%</b>
            </div>
          </div>
          <div className="holding-extremes">
            {(["worst", "best"] as const).map((k) => (
              <div key={k}>
                <small>{k === "best" ? "Highest" : "Lowest"} return</small>
                <b
                  className={
                    stats[k].change < 0
                      ? "down"
                      : stats[k].change > 0
                        ? "up"
                        : ""
                  }
                >
                  {pct(stats[k].change)}
                </b>
                <p>
                  {stats[k].from} → {stats[k].to}
                </p>
              </div>
            ))}
          </div>
          <p>
            {overlap && horizon > 1
              ? "Rolling samples share observations. "
              : !overlap
                ? "Windows begin at the first selected close. "
                : ""}
            Counts use available bars. Price changes exclude fees and may
            reflect corporate actions.
          </p>
          <div style={{ marginTop: 12 }}>
            <button
              onClick={() =>
                downloadCSV(
                  "holding-" + provenance.end,
                  returnCSV(provenance, windows, horizon, overlap),
                )
              }
            >
              Export returns
            </button>
          </div>
        </>
      )}
    </section>
  );
}
