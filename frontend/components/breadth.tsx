import { useState } from "react";
import {
  ArrowUpRight,
  ChartNoAxesCombined,
  GitCompareArrows,
  Layers,
} from "lucide-react";
import Link from "next/link";
import { candles } from "@/lib/mock-data";
import { breadth, trailingChange } from "@/lib/breadth";
import type { Desk } from "./common";
import "./breadth.css";

export function MarketPulse({ desk }: { desk: Desk }) {
  const [universe, setUniverse] = useState("Stocks");
  const [side, setSide] = useState("Gainers");
  const [days, setDays] = useState(1);
  const quotes = desk.data.instruments
    .filter((q) =>
      universe === "Watchlist"
        ? desk.watch.includes(q.symbol)
        : q.group === universe,
    )
    .map((q) =>
      days === 1
        ? q
        : { ...q, change: trailingChange(candles(q, "1D", days + 1), days) },
    );
  const { advances, declines, flat, total } = breadth(quotes);
  const leaders = side === "Gainers" ? advances : declines;
  const scale = Math.max(
    ...advances.concat(declines).map((q) => Math.abs(q.change)),
    0.01,
  );
  return (
    <section className="pulse" aria-label="Market breadth demo">
      <div className="pulseHero">
        <div className="row wrap">
          <h2>Market breadth</h2>
          <small>DEMO</small>
          <select
            className="end"
            aria-label="Breadth universe"
            value={universe}
            onChange={(e) => setUniverse(e.target.value)}
          >
            <option value="Stocks">India stocks</option>
            <option value="Global">Global indices</option>
            <option>Watchlist</option>
          </select>
        </div>
        {!total ? (
          <p>Add a symbol to your watchlist to see its move.</p>
        ) : (
          <>
            <div className="pulseSplit">
              <div
                className="pulseRing"
                style={{
                  background:
                    "conic-gradient(#5de4c0 0 " +
                    (100 * advances.length) / total +
                    "%,#a1afc2 0 " +
                    (100 * (advances.length + flat.length)) / total +
                    "%,#ff8191 0)",
                }}
              >
                <div>
                  <strong>
                    {Math.round((100 * advances.length) / total)}%
                  </strong>
                  <span>advancing</span>
                </div>
              </div>
              <div className="pulseLegend">
                <div>
                  {[1, 5, 21].map((n) => (
                    <button
                      key={n}
                      aria-label={n + " session breadth"}
                      aria-pressed={days === n}
                      onClick={() => setDays(n)}
                    >
                      {n}D
                    </button>
                  ))}
                </div>
                <span>
                  Advances <b>{advances.length}</b>
                </span>
                <span>
                  Unchanged <b>{flat.length}</b>
                </span>
                <span>
                  Declines <b>{declines.length}</b>
                </span>
              </div>
            </div>
          </>
        )}
      </div>
      <div className="pulseMovers">
        <div className="row wrap">
          {["Gainers", "Losers"].map((label) => (
            <button
              key={label}
              aria-pressed={side === label}
              onClick={() => setSide(label)}
            >
              {label}
            </button>
          ))}
          <small className="end">Top 3 · {days}D</small>
        </div>
        {leaders.length === 0 && <p>No {side.toLowerCase()} in this group.</p>}
        {leaders.slice(0, 3).map((item) => (
          <button
            className="pulseQuote"
            key={item.symbol}
            onClick={() => desk.open(item.symbol)}
            aria-label={"Open demo chart for " + item.symbol}
          >
            <b>{item.symbol}</b>
            <i style={{ width: (Math.abs(item.change) / scale) * 100 + "%" }} />
            <span>
              {item.change > 0 ? "+" : ""}
              {item.change.toFixed(2)}%
            </span>
          </button>
        ))}
      </div>
      <div className="pulseLinks">
        <Link href="/compare" className="pulsePair">
          <GitCompareArrows /> Compare markets <ArrowUpRight />
        </Link>
        <Link href="/explore" className="pulseExplore">
          <ChartNoAxesCombined />
          <b>Market explorer</b>
          <ArrowUpRight />
        </Link>
        <Link href="/options" className="pulseChain">
          <Layers />
          Options chain <ArrowUpRight />
        </Link>
      </div>
    </section>
  );
}
