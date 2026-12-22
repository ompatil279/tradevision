import Link from "next/link";
import { useState } from "react";
import { candles } from "@/lib/mock-data";
import {
  type Desk,
  Panel,
  Delta,
  Empty,
  Favorite,
  Select,
  Tabs,
  num,
  Quotes,
  Jump,
} from "./common";
import {
  Events,
  Outlook,
  PriceChart,
  ranked,
  Result,
  Risks,
  Stories,
  Watch,
} from "./dashboard";
import { routes, type Page } from "@/lib/routes";

export function Research({ desk, page }: { desk: Desk; page: Page }) {
  const d = desk.data,
    all = d.instruments,
    stocks = ranked(all);
  const [filter, setFilter] = useState("All"),
    [sort, setSort] = useState("Default"),
    [query, search] = useState("");
  const [sector, setSector] = useState(() =>
    typeof window === "undefined"
      ? "All sectors"
      : new URLSearchParams(location.search).get("sector") || "All sectors",
  );
  const [limit, setLimit] = useState("");
  const text = (
    <input
      type="search"
      placeholder="Search…"
      aria-label="Filter results"
      value={query}
      onChange={(e) => search(e.target.value)}
    />
  );
  const match = (s: string) => s.toLowerCase().includes(query.toLowerCase());
  const panelTitle = routes[page];
  const stored = (
    <Link href="/data" className="more">
      Open stored market data →
    </Link>
  );
  if (page === "history") {
    const rows = d.history.filter(
      (r) => filter === "All" || r.direction === filter,
    );
    return (
      <Panel
        title="Prediction history"
        action={
          <Tabs
            items={["All", "Bullish", "Bearish"]}
            value={filter}
            set={setFilter}
          />
        }
      >
        <Result desk={desk} />
        <p>Overall sample · one-session forecasts</p>
        {rows.map((r) => (
          <div className="quote wrap" key={r.symbol}>
            <button onClick={() => desk.open(r.symbol)}>{r.symbol}</button>
            <small>{r.date}</small>
            <span>{r.direction}</span>
            <Delta n={r.change} />
            <b>
              {r.change > 0 === (r.direction === "Bullish") ? "Hit" : "Miss"}
            </b>
          </div>
        ))}
      </Panel>
    );
  }
  if (["news", "calendar", "geopolitics"].includes(page)) {
    const rows =
      page === "news" ? d.news : page === "calendar" ? d.calendar : d.risks;
    const col = page === "calendar" ? 2 : 1;
    const selected = rows.filter(
      (r) => (filter === "All" || r[col] === filter) && match(r.join(" ")),
    );
    return (
      <Panel title={panelTitle}>
        <div className="row wrap filters">
          {text}
          <Select
            label="Category"
            items={["All", ...new Set(rows.map((r) => r[col]))]}
            value={filter}
            onChange={setFilter}
          />
        </div>
        {page === "news" ? (
          <Stories rows={selected} />
        ) : page === "calendar" ? (
          <Events rows={selected} />
        ) : (
          <Risks rows={selected} />
        )}
      </Panel>
    );
  }
  if (page === "technical") {
    const item = all.find((a) => a.symbol === desk.symbol)!;
    const bars = candles(item, "1D"),
      mean = (n: number) => bars.slice(-n).reduce((s, b) => s + b.close, 0) / n;
    return (
      <div className="stack">
        {stored}
        <PriceChart desk={desk} />
        <Panel title="Daily indicators">
          <div className="metrics">
            {[10, 20, 50].map((n) => (
              <div key={n}>
                SMA {n}
                <strong>{num(mean(n))}</strong>
                <Delta n={(item.price / mean(n) - 1) * 100} />
              </div>
            ))}
          </div>
          <p>
            Distance from each daily moving average. These values stay on the
            daily timeframe.
          </p>
        </Panel>
        <Watch desk={desk} />
      </div>
    );
  }
  if (page === "global" || page === "metals") {
    const items = all.filter(
      (a) => a.group === (page === "global" ? "Global" : "Metals"),
    );
    const shown = items.find((a) => a.symbol === desk.symbol) ?? items[0];
    return (
      <div className="stack">
        <Panel title={panelTitle}>
          <Quotes desk={desk} items={items} stars />
        </Panel>
        <PriceChart
          desk={{
            ...desk,
            symbol: shown.symbol,
            data: { ...d, instruments: items },
          }}
        />
        {page === "metals" && (
          <Panel title="Gold / silver ratio">
            <strong className="price">
              {num((items[0].price * 100) / items[1].price)}
            </strong>
            <p>Gold per kg divided by silver per kg.</p>
          </Panel>
        )}
      </div>
    );
  }
  const predict = page === "predictions",
    fund = page === "fundamental" || page === "screener";
  const items = (page === "markets" ? all : stocks).filter(
    (a) =>
      match(a.symbol + " " + a.name) &&
      (sector === "All sectors" || a.sector === sector) &&
      (!limit || a.pe <= Number(limit)) &&
      (filter === "All" ||
        (filter === "Bullish"
          ? a.score > 0
          : filter === "Bearish"
            ? a.score < 0
            : a.group === filter)),
  );
  if (sort !== "Default")
    items.sort((a, b) =>
      sort === "Price ↓"
        ? b.price - a.price
        : sort === "Change ↓"
          ? b.change - a.change
          : sort === "Change ↑"
            ? a.change - b.change
            : a.symbol.localeCompare(b.symbol),
    );
  return (
    <div className="stack">
      {predict && <Outlook desk={desk} />}
      {page === "markets" && stored}
      <Panel
        title={predict ? "One-session outlook" : panelTitle}
        action={<small>{items.length} instruments</small>}
      >
        <div className="row wrap filters">
          {text}
          {fund ? (
            <>
              <Select
                label="Sector"
                value={sector}
                items={["All sectors", ...new Set(stocks.map((a) => a.sector))]}
                onChange={setSector}
              />
              <input
                aria-label="Maximum P/E"
                value={limit}
                onChange={(e) => setLimit(e.target.value)}
                type="number"
                min="0"
                placeholder="Max P/E"
              />
            </>
          ) : (
            <Select
              label="Group"
              items={
                predict
                  ? ["All", "Bullish", "Bearish"]
                  : ["All", ...new Set(all.map((a) => a.group))]
              }
              value={filter}
              onChange={setFilter}
            />
          )}
          <Select
            label="Sort"
            items={["Default", "Name", "Price ↓", "Change ↓", "Change ↑"]}
            value={sort}
            onChange={setSort}
          />
          <button
            className="more"
            onClick={() => {
              search("");
              setSector("All sectors");
              setLimit("");
              setFilter("All");
              setSort("Default");
            }}
          >
            Reset
          </button>
        </div>
        {items.length ? (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Instrument</th>
                  <th>Last</th>
                  <th>Change</th>
                  {fund ? (
                    <>
                      <th>Sector</th>
                      <th>P/E</th>
                      <th>ROE</th>
                    </>
                  ) : predict ? (
                    <>
                      <th>Direction</th>
                      <th>Confidence</th>
                    </>
                  ) : (
                    <th>Market</th>
                  )}
                </tr>
              </thead>
              <tbody>
                {items.map((a) => (
                  <tr key={a.symbol}>
                    <td>
                      <div className="row">
                        <Favorite s={a.symbol} desk={desk} />
                        <button onClick={() => desk.open(a.symbol)}>
                          {a.symbol}
                        </button>
                      </div>
                      <small>{a.name}</small>
                    </td>
                    <td>
                      {num(a.price)} <small>{a.unit}</small>
                    </td>
                    <td>
                      <Delta n={a.change} />
                    </td>
                    {fund ? (
                      <>
                        <td>{a.sector}</td>
                        <td>{a.pe}</td>
                        <td>{a.roe}%</td>
                      </>
                    ) : predict ? (
                      <>
                        <td className={a.score > 0 ? "up" : "down"}>
                          {a.score > 0 ? "Bullish" : "Bearish"}
                        </td>
                        <td>{Math.abs(a.score)}%</td>
                      </>
                    ) : (
                      <td>{a.group}</td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty />
        )}
      </Panel>
      {predict && <Jump to="history">Review prediction history</Jump>}
    </div>
  );
}
