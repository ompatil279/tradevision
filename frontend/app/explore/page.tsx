"use client";

import { Holding } from "./holding";
import { Recoveries } from "./recoveries";
import { Calendar } from "./calendar";
import { Trace } from "./trace";
import ResearchShell from "@/components/research-shell";
import { useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { Layers, RefreshCw } from "lucide-react";
import { api, type Collection } from "@/lib/api";
import { annualCoverage, periodRows, calendarDay, describe, type Candle } from "@/lib/explore";
import { readPrices } from "@/lib/explore-csv";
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
  const [local, setLocal] = useState<ReturnType<typeof readPrices>>();
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  async function openFiles(files: File[]) {
    if (!files.length) return;
    setBusy(true);
    setFailure("");
    setLocal(undefined);
    try {
      if (files.length > 30 || files.reduce((sum,file) => sum + file.size, 0) > 5000000)
        throw Error("Select up to 30 files totalling 5 MB or less.");
      setLocal(readPrices(await Promise.all(files.map(file => file.text())), calendarDay(new Date().toISOString(), "Asia/Kolkata")));
    } catch (error) {
      setFailure((error as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const [term, setTerm] = useState(link.get("symbol") ?? "NIFTY 50");
  const [offset, setOffset] = useState(0);
  const [pick, setPick] = useState(link.get("asset") + "/" + link.get("source"));
  const [interval, setIntervalMinutes] = useState(0);
  const stored = !local && !busy && !failure;
  const poll = stored && interval ? interval * 60_000 : false;
  const sources = useQuery({
    enabled: stored,
    refetchInterval: poll,
    refetchIntervalInBackground: false,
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
    enabled: stored && !!selected,
    refetchInterval: poll,
    refetchIntervalInBackground: false,
  });
  const data = history.data;
  const refreshing = sources.isFetching || history.isFetching;
  const failedRefresh = sources.isRefetchError || history.isRefetchError;
  const checked = data ? history.dataUpdatedAt : sources.dataUpdatedAt;
  return <ResearchShell>
      <header>
        <div><span className="eyebrow"><Layers /> TRADEVISION / RESEARCH</span>
          <h1>Market explorer</h1>
          <p>Explore daily prices, year by year. Each view uses one source.</p>
        </div>
        {stored && <button disabled={refreshing} onClick={() => { sources.refetch(); if (selected) history.refetch(); }}>
          <RefreshCw /> {refreshing ? "Checking…" : "Refresh"}
        </button>}
      </header>
      <div className="file-box">
        <label>Open daily CSVs locally
          <input type="file" accept=".csv,text/csv" multiple disabled={busy}
            onChange={event => {
              void openFiles(Array.from(event.target.files ?? []));
              event.target.value = "";
            }} />
        </label>
        <p>Choose one or more years of the same index. Dates use IST. Files stay in this tab and are cleared on reload.</p>
        {(local || failure) && <button onClick={() => { setLocal(undefined); setFailure(""); }}>Back to stored prices</button>}
      </div>
      {busy ? <p role="status">Checking files…</p> : failure ? <p role="alert">{failure}</p>
        : local ? <Review rows={local.rows} title={local.name} currency=""
            through={calendarDay(new Date().toISOString(), "Asia/Kolkata")}
            source="Local CSV · Unverified · Raw closes"
            notice={local.duplicates ? local.duplicates + " matching duplicates removed" : ""} />
        : <>
      <div className="finder">
        <label>Find an instrument
          <input type="search" value={term} placeholder="Symbol"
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
      <div className="refresh-line">
        <label>Check stored prices
          <select value={interval} onChange={e => setIntervalMinutes(Number(e.target.value))}>
            <option value="0">Manually</option>
            <option value="1">Every minute</option>
            <option value="5">Every 5 minutes</option>
            <option value="15">Every 15 minutes</option>
          </select>
        </label>
        <div>
          {checked > 0 && <p>Last successful check · {new Date(checked).toLocaleString("en-IN", {
            timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "medium",
          })} IST</p>}
          <small>Checks your database for imported daily bars. This does not update the feed.</small>
        </div>
      </div>
      {failedRefresh && <p role="alert" className="amber">Refresh failed. Displayed results may be out of date.</p>}
      {sources.isError && !sources.data ? <p role="alert">Cannot reach the market API. Check your local service.</p>
        : sources.isPending ? <p>Checking sources…</p>
        : !selected ? <p>No daily series here. Try a different search or import price history.</p>
        : history.isError && !data ? <p role="alert">{history.error.message}</p>
        : !data ? <p>Loading daily bars…</p>
        : <Review key={keyOf(selected)} rows={data.rows} title={selected.symbol}
            currency={data.currency} through={calendarDay(new Date().toISOString(), data.timezone)}
            source={selected.source + " · " + selected.mode + " · Raw closes"}
            notice={[data.stale && "Stale series", data.suspected_gaps > 0 && data.suspected_gaps + " possible gaps",
              data.rows.length === 6000 && "Latest 6,000 bars only"].filter(Boolean).join(" · ")} />}
      </>}
    </ResearchShell>;
}

function Review({ rows, title, currency, through, source, notice }: {
  rows: Candle[]; title: string; currency: string; through: string; source: string; notice: string;
}) {
  const [year, setYear] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  function choose(value: string) {
    setYear(value);
    setStart("");
    setEnd("");
  }
  const invalid = Boolean(start && end && start > end);
  const years = annualCoverage(rows, through);
  const visible = periodRows(rows, year, start, end);
  const stats = describe(visible);
  const provenance = {title, source, currency, start: stats?.first.day ?? "", end: stats?.last.day ?? ""};
  if (!rows.length) return <p>No published prices for this series.</p>;
  return <>
    <section className="surface">
      <div className="eyebrow">{source}</div>
      <h2>{title}</h2>
      <p>{rows.length.toLocaleString("en-IN")} daily bars · {rows[0].day} to {rows[rows.length - 1].day}</p>
      {notice && <p className="amber">{notice}</p>}
      <div className="years" aria-label="Calendar year">
        <button aria-pressed={!year && !start && !end} onClick={() => choose("")}>All years</button>
        {years.map(y => <button key={y.year} aria-pressed={year === y.year} onClick={() => choose(y.year)}>
          {y.year} <small>{y.count || "Missing"}</small>
        </button>)}
      </div>
      <div className="finder date-filter">
        <label>From
          <input type="date" value={start} max={through} onChange={event => {
            setYear("");
            setStart(event.target.value);
          }} />
        </label>
        <label>Through
          <input type="date" value={end} max={through} onChange={event => {
            setYear("");
            setEnd(event.target.value);
          }} />
        </label>
        <button onClick={() => choose("")}>Reset period</button>
      </div>
      {invalid ? <p role="alert">The end date must be on or after the start date.</p>
        : !stats ? <p role="status">No bars for {year || "this date range"} in this source. Import the missing dates or select another series.</p>
        : <>
          <div className="headline">
            <strong>{price(stats.last.close)} <small>{currency}</small></strong>
            <span className={(stats.change ?? 0) < 0 ? "down" : "up"}>{percent(stats.change)} <small>first to last close</small></span>
          </div>
          <p>{stats.first.day} → {stats.last.day} · {visible.length} observations</p>
          <Trace key={[year,start,end].join("/")} rows={visible} />
          <div className="readings">
            <div>Period high<b>{price(stats.high)}</b></div>
            <div>Period low<b>{price(stats.low)}</b></div>
            <div>Max drawdown<b>{percent(stats.drawdown)}</b></div>
          </div>
        </>}
    </section>
    {stats && <Holding provenance={provenance} rows={visible} />}
    {stats && <Recoveries provenance={provenance} rows={visible} zoom={(from,to)=>{
      setYear(""); setStart(from); setEnd(to);
      requestAnimationFrame(()=>document.querySelector(".trace")?.scrollIntoView({block:"center"}));
    }} />}
    <Calendar rows={rows} />
  </>;
}

export default function Page() {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false, refetchOnReconnect: false } } }));
  return <QueryClientProvider client={client}><Suspense fallback={<p>Loading explorer…</p>}><Explorer /></Suspense></QueryClientProvider>;
}
