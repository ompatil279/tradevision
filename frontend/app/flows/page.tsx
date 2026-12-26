"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowLeft, Download, Landmark } from "lucide-react";
import { flowExample, flowSummary, monthlyFlows, streak, parseFlows, type Flow } from "@/lib/flows";
import "../explore/explore.css";
import "./flows.css";

const currency = new Intl.NumberFormat("en-IN", {
  minimumFractionDigits: 2, maximumFractionDigits: 2, signDisplay: "exceptZero",
});
const amount = (value: number) => currency.format(value / 100);

export default function Flows() {
  const [data, show] = useState<{ rows: Flow[]; demo: boolean }>();
  const [error, report] = useState("");
  const [reading, wait] = useState(false);
  async function load(file: File) {
    wait(true);
    show(undefined);
    report("");
    try {
      if (file.size > 2000000) throw Error("Select a file of 2 MB or less.");
      const raw = await file.text();
      show({ rows: parseFlows(raw), demo: raw.trim().replaceAll("\r","") === flowExample });
    } catch (e) {
      report((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return <div className="app explorer flowDesk">
    <main>
      <nav>
        <Link href="/"><ArrowLeft /> Dashboard</Link>
        <Link href="/explore">Market explorer ↗</Link>
        <Link href="/options">Options chain ↗</Link>
      </nav>
      <header>
        <div>
          <div className="eyebrow"><Landmark /> TRADEVISION / INDIA</div>
          <h1>Institutional flows</h1>
          <p>Compare foreign (FII) and domestic (DII) institutional buying and selling in ₹ crore.</p>
        </div>
        <a download="example-flows.csv" href={"data:text/csv;charset=utf-8," + encodeURIComponent(flowExample)}>
          <Download /> Example CSV
        </a>
      </header>
      <div className="file-box">
        <label>Open daily flows
          <input type="file" disabled={reading} accept=".csv,text/csv" onChange={event => {
            const file = event.target.files?.[0];
            if (file) void load(file);
            event.target.value = "";
          }} />
        </label>
        <p>Local files stay in this tab. Use a single market segment, source and currency unit.</p>
        <button disabled={reading} onClick={() => {
          report("");
          show({ rows: parseFlows(flowExample), demo: true });
        }}>Try demo</button>
        {data && <button onClick={() => show(undefined)}>Clear</button>}
      </div>
      {reading && <p role="status">Reading activity…</p>}
      {error && <p role="alert">{error}</p>}
      {data && <Review key={String(data.demo)} {...data} />}
      <details className="surface" open={!data}>
        <summary>CSV format and interpretation</summary>
        <p>Use one row per session in YYYY-MM-DD format with either header below. Enter ₹ crore amounts without commas, quotes or currency symbols. Up to two decimal places and 6,000 sessions are supported.</p>
        <code>date,fii_net,dii_net</code>
        <code>date,fii_buy,fii_sell,dii_buy,dii_sell</code>
        <p>Net equals purchases minus sales. Negative values indicate net selling. Opposite sessions count days where one group bought on net and the other sold on net. Missing dates are excluded. No live data is fetched.</p>
      </details>
    </main>
  </div>;
}

function Review({ rows, demo }: { rows: Flow[]; demo: boolean }) {
  const [windowSize, choose] = useState(20);
  const [opposite, filter] = useState(false);
  const [month, setMonth] = useState("");
  const [page, setPage] = useState(0);
  const months = monthlyFlows(rows);
  const visible = month ? rows.filter(row => row.day.startsWith(month)) : rows.slice(-windowSize);
  const foreign = streak(visible,"fii");
  const domestic = streak(visible,"dii");
  const summary = flowSummary(visible);
  const entries = visible.filter(row => !opposite ||
    (row.fii !== 0 && row.dii !== 0 && Math.sign(row.fii) !== Math.sign(row.dii))).reverse();
  const max = Math.max(1, ...entries.flatMap(row => [Math.abs(row.fii), Math.abs(row.dii)]));
  return <section className="surface">
    <div className="eyebrow">{demo ? "SYNTHETIC DEMO" : "LOCAL CSV · UNVERIFIED"} / ₹ CRORE</div>
    <h2>Net activity</h2>
    <p>{visible[0].day} → {visible[visible.length-1].day} · {visible.length} supplied sessions</p>
    <div className="years">
      {[5,20,60,0].map(n => <button key={n} aria-pressed={!month && windowSize === n}
        onClick={() => { choose(n); setMonth(""); setPage(0); }}>{n ? "Last " + n : "All sessions"}</button>)}
    </div>
    <div className="monthStrip" role="region" aria-label="Combined monthly totals for the full file">
      {months.map(item => (
        <button key={item.month} aria-pressed={month === item.month}
          onClick={() => { setMonth(month === item.month ? "" : item.month); setPage(0); }}>
          <span>{item.month}</span>
          <strong>{amount(item.combined)}</strong>
          <small>{item.sessions} sessions</small>
        </button>
      ))}
    </div>
    <small>Monthly combined net · full file. Select a month for daily detail. Partial months use only supplied dates.</small>
    <div className="readings" role="status">
      <div>Foreign net<b>{amount(summary.fii)}</b></div>
      <div>Domestic net<b>{amount(summary.dii)}</b></div>
      <div>Combined net<b>{amount(summary.combined)}</b></div>
      <div>Opposite sessions<b>{summary.opposed} / {visible.length}</b></div>
    </div>
    <p className="streaks">Latest run in this selection · FII {foreign.direction} for {foreign.length} · DII {domestic.direction} for {domestic.length} (supplied sessions)</p>
    <div className="years">
      <button aria-pressed={opposite} onClick={() => { filter(!opposite); setPage(0); }}>Only opposite sessions</button>
      <small>Filters the table only. Totals cover the whole period.</small>
    </div>
    <div className="flowLegend"><span>← Net selling</span><b>0</b><span>Net buying →</span></div>
    {!entries.length ? <p>No opposite sessions in this period.</p> :
      <div key={[windowSize,month,page,String(opposite)].join("/")} className="flowScroll" tabIndex={0} role="region" aria-label="Daily institutional activity">
        <table>
          <thead><tr><th>Session</th><th>FII</th><th>FII and DII</th><th>DII</th><th>Combined</th></tr></thead>
          <tbody>{entries.slice(page * 50, page * 50 + 50).map(row => (
            <tr key={row.day}>
              <th scope="row">{row.day}</th>
              <td className="foreign">{amount(row.fii)}</td>
              <td aria-hidden="true">
                <div className="flowBars">
                  {[row.fii,row.dii].map((value,i) => {
                    const width = 50 * Math.abs(value) / max;
                    return <i key={i} style={{ width: width + "%", marginLeft: (value < 0 ? 50 - width : 50) + "%" }} />;
                  })}
                </div>
              </td>
              <td className="domestic">{amount(row.dii)}</td>
              <td>{amount(row.fii + row.dii)}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>}
    {entries.length > 50 && <div className="years">
      <button disabled={page === 0} onClick={() => setPage(page-1)}>Newer</button>
      <span role="status">{page * 50 + 1}–{Math.min(entries.length,page * 50 + 50)} of {entries.length}</span>
      <button disabled={(page+1)*50 >= entries.length} onClick={() => setPage(page+1)}>Older</button>
    </div>}
    <small>Newest first. The blue bar shows FII activity and the mint bar shows DII activity. Both use the same scale across all matching rows.</small>
  </section>;
}
