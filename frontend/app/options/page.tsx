"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowLeft, ChartColumn, Download } from "lucide-react";
import { compareChain, example, optionTotals, parseChain, type Chain } from "@/lib/options";
import "../explore/explore.css";
import "./options.css";

const format = new Intl.NumberFormat("en-IN",{ maximumFractionDigits: 6 });

export default function Options() {
  const [snapshot, setSnapshot] = useState<Chain>();
  const [status, setStatus] = useState<"empty" | "reading" | "example" | "file" | "error">("empty");
  const [error, setError] = useState("");
  async function open(file: File) {
    setStatus("reading");
    setSnapshot(undefined);
    try {
      if (file.size > 2000000) throw Error("Choose a file of 2 MB or less.");
      setSnapshot(parseChain(await file.text()));
      setStatus("file");
    } catch (reason) {
      setStatus("error");
      setError((reason as Error).message);
    }
  }
  return (
    <div className="app explorer optionsLab">
      <main>
        <nav>
          <Link href="/"><ArrowLeft /> Dashboard</Link>
          <Link href="/explore">Market explorer ↗</Link>
        </nav>
        <header>
          <div>
            <span className="eyebrow"><ChartColumn /> TRADEVISION / DERIVATIVES</span>
            <h1>Options chain</h1>
            <p>Compare calls and puts across strikes for one underlying and one observation date.</p>
          </div>
          <a href={"data:text/csv;charset=utf-8," + encodeURIComponent(example)} download="example-chain.csv">
            <Download /> Example CSV
          </a>
        </header>
        <section className="file-box">
          <label>Open a local snapshot
            <input type="file" accept=".csv,text/csv" disabled={status === "reading"}
              onChange={event => {
                const file = event.target.files?.[0];
                if (file) void open(file);
                event.target.value = "";
              }} />
          </label>
          <p>File contents stay in this tab. Use the example column order and unquoted fields. Up to 5,000 rows.</p>
          <button disabled={status === "reading"} onClick={() => {
            setSnapshot(parseChain(example));
            setStatus("example");
          }}>Try demo</button>
          {snapshot && <button onClick={() => { setSnapshot(undefined); setStatus("empty"); }}>Clear</button>}
        </section>
        {status === "reading" && <p role="status">Checking snapshot…</p>}
        {status === "error" && <p role="alert">{error}</p>}
        {snapshot && <ChainView key={status} chain={snapshot} demo={status === "example"} />}
        <details className="surface" open={!snapshot}>
          <summary>Snapshot format and calculations</summary>
          <p>Use symbol, as_of, expiry, strike, call_oi, put_oi, call_volume and put_volume in that order.
            Dates use YYYY-MM-DD. Enter all counts in contracts with no thousands separators. Keep each strike unique within its expiry.</p>
          <p>Open interest counts outstanding contracts. Volume counts traded contracts for the supplied period.
            Each ratio divides total puts by total calls for the selected metric and expiry.
            A dash means zero calls. Missing strikes can change the result. No market feed or price forecast is used.</p>
        </details>
      </main>
    </div>
  );
}

function ChainView({ chain, demo }: { chain: Chain; demo: boolean }) {
  const dates = Array.from(chain.expiries.keys()).sort();
  const [expiry, choose] = useState(dates[0]);
  const [volume, setVolume] = useState(false);
  const rows = chain.expiries.get(expiry) ?? [];
  const totals = optionTotals(rows,volume);
  const values = rows.map(row => ({
    strike: row.strike, call: volume ? row.callVolume : row.calls, put: volume ? row.putVolume : row.puts,
  }));
  const max = Math.max(1,...values.flatMap(v => [v.call,v.put]));
  return (
    <section className="surface">
      <span className="eyebrow">{demo ? "SYNTHETIC DEMO" : "LOCAL CSV · UNVERIFIED"} / {chain.day}</span>
      <h2>{chain.symbol}</h2>
      <div className="years">
        <label>Expiry{" "}
          <select value={expiry} onChange={e => choose(e.target.value)}>
            {dates.map(date => <option key={date}>{date}</option>)}
          </select>
        </label>
        <button aria-pressed={!volume} onClick={() => setVolume(false)}>Open interest</button>
        <button aria-pressed={volume} onClick={() => setVolume(true)}>Volume</button>
      </div>
      <div className="readings" role="status">
        <div>Call contracts<b>{format.format(totals.calls)}</b></div>
        <div>Put contracts<b>{format.format(totals.puts)}</b></div>
        <div>Put/call ratio<b>{totals.ratio == null ? "—" : totals.ratio.toFixed(3)}</b></div>
        <div>Strikes<b>{rows.length}</b></div>
      </div>
      <div className="chainScroll" tabIndex={0} role="region" aria-label="Strike distribution">
        <table>
          <thead><tr><th>Calls</th><th>Strike</th><th>Puts</th></tr></thead>
          <tbody>{values.map(v => (
            <tr key={v.strike}>
              <td><i style={{width: 100 * v.call / max + "%"}} /><span>{format.format(v.call)}</span></td>
              <th scope="row">{format.format(v.strike)}</th>
              <td><i style={{width: 100 * v.put / max + "%"}} /><span>{format.format(v.put)}</span></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <small>Both sides share a scale. The longest bar represents {format.format(Math.max(totals.calls,totals.puts) ? max : 0)} contracts.</small>
      {!demo && <Changes current={chain} expiry={expiry} volume={volume} />}
    </section>
  );
}

const signed = new Intl.NumberFormat("en-IN", { signDisplay: "exceptZero" });
function Changes({ current, expiry, volume }: { current: Chain; expiry: string; volume: boolean }) {
  const [prior, store] = useState<Chain>();
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  async function choose(file: File) {
    setBusy(true);
    store(undefined);
    setMessage("");
    try {
      if (file.size > 2000000) throw Error("Choose a file of 2 MB or less.");
      const parsed = parseChain(await file.text());
      compareChain(current, parsed, expiry, volume);
      store(parsed);
    } catch (error) {
      setMessage((error as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const result = prior && compareChain(current,prior,expiry,volume);
  return (
    <div className="chainChanges">
      <h2>Compare an earlier snapshot</h2>
      <div className="file-box">
        <label>Earlier CSV for {current.symbol}
          <input type="file" disabled={busy} accept=".csv,text/csv" onChange={e => {
            const file = e.target.files?.[0];
            if (file) void choose(file);
            e.target.value = "";
          }} />
        </label>
        <p>Use the same contract units and data source for both dates. Compare volume over equal reporting periods.</p>
        {prior && <button onClick={() => store(undefined)}>Remove comparison</button>}
      </div>
      {busy && <p role="status">Checking earlier file…</p>}
      {message && <p role="alert">{message}</p>}
      {prior && !result && <p role="status">No comparison for {expiry}. Choose an expiry shared by both files.</p>}
      {prior && result && <>
        <p>{prior.day} → {current.day} · {volume ? "Volume" : "Open interest"} · {expiry} expiry</p>
        <div className="readings" role="status">
          <div>Matched strikes<b>{result.matched} / {result.rows.length}</b></div>
          <div>Call change<b>{result.matched ? signed.format(result.calls) : "—"}</b></div>
          <div>Put change<b>{result.matched ? signed.format(result.puts) : "—"}</b></div>
        </div>
        <div className="chainScroll" tabIndex={0} role="region" aria-label="Changes by strike">
          <table>
            <thead><tr><th>Call change</th><th>Strike</th><th>Put change</th></tr></thead>
            <tbody>{result.rows.map(row => (
              <tr key={row.strike}>
                <td>{row.calls == null ? "—" : signed.format(row.calls)}</td>
                <th scope="row">{format.format(row.strike)}
                  {row.calls == null && <small>{row.status}</small>}
                </th>
                <td>{row.puts == null ? "—" : signed.format(row.puts)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        <small>Changes use current minus earlier counts for matching strikes only. A missing row does not imply zero contracts.</small>
      </>}
    </div>
  );
}
