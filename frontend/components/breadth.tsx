import { useState } from "react";
import { ArrowUpRight, ChartNoAxesCombined } from "lucide-react";
import Link from "next/link";
import { breadth } from "@/lib/breadth";
import type { Desk } from "./common";
import "./breadth.css";

export function MarketPulse({ desk }: { desk: Desk }) {
  const [universe, setUniverse] = useState("Stocks");
  const [side, setSide] = useState("Gainers");
  const quotes = desk.data.instruments.filter(q => universe === "Watchlist"
    ? desk.watch.includes(q.symbol) : q.group === universe);
  const { advances, declines, flat, total } = breadth(quotes);
  const leaders = side === "Gainers" ? advances : declines;
  const scale = Math.max(...advances.concat(declines).map(q => Math.abs(q.change)), 0.01);
  return <section className="pulse" aria-label="Market breadth demo">
    <div className="pulseHero">
      <div className="row wrap">
        <h2>Market breadth</h2><small>DEMO</small>
        <select className="end" aria-label="Breadth universe" value={universe} onChange={e => setUniverse(e.target.value)}>
          <option value="Stocks">India stocks</option>
          <option value="Global">Global indices</option>
          <option>Watchlist</option>
        </select>
      </div>
      {!total ? <p>Add a symbol to your watchlist to see its move.</p> : <>
        <div className="row pulseFigure"><strong>{Math.round(100 * advances.length / total)}%</strong>
          <span>advancing<br />of {total} instruments</span></div>
        <div className="pulseBar" aria-hidden="true">
          {[advances, flat, declines].map((group,i) => group.length > 0 &&
            <i key={i} style={{ flex: group.length, background: ["#52e0bf","#a1afc2","#ff8191"][i] }} />)}
        </div>
        <div className="row wrap pulseCounts">
          <span>↑ {advances.length} up</span><span>{flat.length} flat</span><span>↓ {declines.length} down</span>
        </div>
      </>}
    </div>
    <div className="pulseMovers">
      <div className="row wrap">
        {["Gainers","Losers"].map(label => <button key={label} aria-pressed={side === label}
          onClick={() => setSide(label)}>{label}</button>)}
        <small className="end">Top 3 · Demo</small>
      </div>
      {leaders.length === 0 && <p>No {side.toLowerCase()} in this group.</p>}
      {leaders.slice(0,3).map(item => <button className="pulseQuote" key={item.symbol}
        onClick={() => desk.open(item.symbol)} aria-label={"Open demo chart for " + item.symbol}>
        <b>{item.symbol}</b>
        <i style={{width: Math.abs(item.change) / scale * 100 + "%"}} />
        <span>{item.change > 0 ? "+" : ""}{item.change.toFixed(2)}%</span>
      </button>)}
    </div>
    <div className="pulseLinks">
    <Link href="/explore" className="pulseExplore">
      <ChartNoAxesCombined /><b>Market explorer</b>
      <span>Open stored history or your own CSVs</span>
      <ArrowUpRight />
    </Link>
    <Link href="/options" className="pulseChain">Options chain <ArrowUpRight /></Link>
    </div>
  </section>;
}
