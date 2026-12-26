"use client";

import { Trace } from "./trace";
import Link from "next/link";
import { useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { ArrowLeft, Layers, RefreshCw } from "lucide-react";
import { api, type Collection } from "@/lib/api";
import { annualCoverage, calendarDay, describe, type Candle } from "@/lib/explore";
import "./explore.css";

type Source = { asset_id: number; symbol: string; source: string; mode: string; timeframe: string; code: string };
type Series = {
  timezone: string; currency: string; stale: boolean; suspected_gaps: number;
  bars: (Omit<Candle, "day"> & { observed_at: string })[];
};
const price = (n: number) => n.toLocaleString("en-IN", { maximumFractionDigits: 4 });
const percent = (n: number | null) => n == null ? "—" : (n > 0 ? "+" : "") + n.toFixed(2) + "%";
const keyOf = (s: Source) => s.asset_id + "/" + s.source;

function Explorer() {
  const link = useSearchParams();
  const [term, setTerm] = useState(link.get("symbol") ?? "NIFTY 50");
  const [offset, setOffset] = useState(0);
  const [pick, setPick] = useState(link.get("asset") + "/" + link.get("source"));
  const sources = useQuery({
    queryKey: ["daily", term, offset],
    queryFn: () => api<Collection<Source>>("market/coverage?limit=100&offset=" + offset + "&q=" + encodeURIComponent(term)),
  });
  const choices = sources.data?.items.filter(s => s.timeframe === "1d") ?? [];
  const selected = choices.find(s => keyOf(s) === pick)
    ?? choices.find(s => s.mode !== "simulated" && s.symbol === term)
    ?? choices.find(s => s.mode !== "simulated") ?? choices[0];
  const params = new URLSearchParams({ asset_id: String(selected?.asset_id),
    source: selected?.source ?? "", timeframe: "1d", limit: "6000", basis: "raw" });
  const history = useQuery({
    queryKey: ["history", params.toString()],
    queryFn: async () => {
      const data = await api<Series>("market/series?" + params);
      const fmt = new Intl.DateTimeFormat("sv-SE", { timeZone: data.timezone });
      return { ...data, rows: data.bars.map(b => ({ ...b, day: fmt.format(new Date(b.observed_at)) })) };
    },
    enabled: !!selected,
  });
  const data = history.data;
  return <div className="app explorer">
    <main>
      <nav><Link href="/"><ArrowLeft /> Dashboard</Link><Link href="/data">Data sources ↗</Link></nav>
      <header>
        <div><span className="eyebrow"><Layers /> TRADEVISION / RESEARCH</span>
          <h1>Market explorer</h1>
          <p>Explore daily prices, year by year. Each view uses one source.</p>
        </div>
        <button onClick={() => { sources.refetch(); if (selected) history.refetch(); }}>
          <RefreshCw /> Refresh
        </button>
      </header>
      <div className="finder">
        <label>Find an instrument
          <input type="search" value={term} placeholder="Symbol or name"
            onChange={e => { setTerm(e.target.value); setOffset(0); setPick(""); }} />
        </label>
        <label>Daily series
          <select disabled={!selected} value={selected ? keyOf(selected) : ""} onChange={e => setPick(e.target.value)}>
            {!selected && <option value="">No selection</option>}
            {choices.map(s => <option key={keyOf(s)} value={keyOf(s)}>{s.symbol} · {s.code} · {s.source} · {s.mode}</option>)}
          </select>
        </label>
        {offset > 0 && <button onClick={() => setOffset(offset - 100)}>Previous</button>}
        {sources.data?.next_offset != null && <button onClick={() => setOffset(offset + 100)}>Next</button>}
      </div>
      {sources.isError ? <p role="alert">Cannot reach the market API. Check your local service.</p>
        : sources.isPending ? <p>Checking sources…</p>
        : !selected ? <p>No daily series here. Try a different search or import price history.</p>
        : history.isError ? <p role="alert">{history.error.message}</p>
        : !data ? <p>Loading daily bars…</p>
        : <Review key={keyOf(selected)} rows={data.rows} title={selected.symbol}
            currency={data.currency} through={calendarDay(new Date().toISOString(), data.timezone)}
            source={selected.source + " · " + selected.mode + " · Raw closes"}
            notice={[data.stale && "Stale series", data.suspected_gaps > 0 && data.suspected_gaps + " possible gaps",
              data.rows.length === 6000 && "Latest 6,000 bars only"].filter(Boolean).join(" · ")} />}
    </main>
  </div>;
}

function Review({ rows, title, currency, through, source, notice }: {
  rows: Candle[]; title: string; currency: string; through: string; source: string; notice: string;
}) {
  const [year, choose] = useState("");
  const years = annualCoverage(rows, through);
  const visible = rows.filter(b => b.day.startsWith(year));
  const stats = describe(visible);
  if (!rows.length) return <p>No published prices for this series.</p>;
  return <>
    <section className="surface">
      <div className="eyebrow">{source}</div>
      <h2>{title}</h2>
      <p>{rows.length.toLocaleString("en-IN")} daily bars · {rows[0].day} to {rows[rows.length - 1].day}</p>
      {notice && <p className="amber">{notice}</p>}
      <div className="years" aria-label="Calendar year">
        <button aria-pressed={!year} onClick={() => choose("")}>All years</button>
        {years.map(y => <button key={y.year} aria-pressed={year === y.year} onClick={() => choose(y.year)}>
          {y.year} <small>{y.count || "Missing"}</small>
        </button>)}
      </div>
      {!stats ? <p role="status">No bars for {year} in this source. Import the missing dates or select another series.</p>
        : <>
          <div className="headline">
            <strong>{price(stats.last.close)} <small>{currency}</small></strong>
            <span className={(stats.change ?? 0) < 0 ? "down" : "up"}>{percent(stats.change)} <small>first to last close</small></span>
          </div>
          <p>{stats.first.day} → {stats.last.day} · {visible.length} observations</p>
          <Trace key={year} rows={visible} />
          <div className="readings">
            <div>Period high<b>{price(stats.high)}</b></div>
            <div>Period low<b>{price(stats.low)}</b></div>
            <div>Max drawdown<b>{percent(stats.drawdown)}</b></div>
          </div>
        </>}
    </section>
  </>;
}

export default function Page() {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: false } } }));
  return <QueryClientProvider client={client}><Suspense fallback={<p>Loading explorer…</p>}><Explorer /></Suspense></QueryClientProvider>;
}
