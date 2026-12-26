"use client";
import { exposure, stress } from "@/lib/exposure";
import { useState, useEffect, useRef, type FormEvent } from "react";
import {
  Wallet,
  ShieldCheck,
  Bell,
  ArrowRightLeft,
  Pause,
  RefreshCw,
  BookOpen,
  ChartSpline,
} from "lucide-react";
import { api } from "@/lib/api";
import { Panel, tone, Empty } from "./common";
import { downloadJournal, reviewNotes, type JournalNote } from "@/lib/journal";
import "./paper.css";
type Asset = { id: number; symbol: string; ai: boolean };
type Settings = {
  risk_pct: number;
  daily_pct: number;
  drawdown_pct: number;
  sector_pct: number;
  correlation_pct: number;
  volatility_pct: number;
  cost_bp: number;
  slip_bp: number;
  horizon: number;
  automation: number | null;
  email: boolean;
  telegram: boolean;
  browser: boolean;
  suspended: boolean;
};
type Order = {
  id: number;
  symbol: string;
  side: string;
  kind: string;
  qty: number;
  price?: number;
  stop?: number;
  target?: number;
  status: string;
  reason?: string;
  submitted: string;
  finished?: string;
  fill?: number;
  pnl?: number;
  fee?: number;
  slippage?: number;
  entry?: number;
  note: string;
  version?: string;
  predicted?: string;
  bar_start?: string;
  bar_end?: string;
};
type Position = {
  symbol: string;
  qty: number;
  mark: number;
  entry: number;
  basis: number;
  marked: string;
  sector: string;
  stop: number;
  target?: number;
};
type Point = {
  day: string;
  equity: number;
  performance: number;
  benchmark: number | null;
  comparable: number | null;
};
type Book = {
  capital: number;
  cash: number;
  equity: number;
  realised: number;
  unrealised: number;
  fees: number;
  slippage: number;
  performance: number;
  drawdown: number;
  daily: number;
  source: string;
  frame: string;
  blocked: string;
  controls: Settings;
  orders: Order[];
  positions: Record<string, Position>;
  updated: string;
  curve: Point[];
  journal: JournalNote[];
  rules: { symbol: string; kind: string; level: number; id: number }[];
  messages: {
    id: number;
    kind: string;
    text: string;
    at: string;
    channels: string[];
    delivery: Record<string, string>;
  }[];
};
type Desk = {
  assets: Asset[];
  sources: { name: string; mode: string }[];
  book: Book | null;
};
const rs = (v?: number | null) =>
  v == null
    ? "—"
    : v.toLocaleString("en-IN", { style: "currency", currency: "INR" });
const date = (s?: string) =>
  s
    ? new Date(s).toLocaleString("en-IN", {
        dateStyle: "medium",
        timeStyle: "short",
        timeZone: "Asia/Kolkata",
      }) + " IST"
    : "—";
const limits = {
  risk_pct: "Trade risk %",
  daily_pct: "Daily loss %",
  drawdown_pct: "Max drawdown %",
  sector_pct: "Sector cap %",
  correlation_pct: "Correlation cap %",
  volatility_pct: "Annual volatility %",
  cost_bp: "Cost per side · bp",
  slip_bp: "Slippage · bp",
};
const sections = ["Portfolio", "Orders", "Journal", "Risk & AI", "Alerts"];
function values(e: FormEvent<HTMLFormElement>) {
  e.preventDefault();
  return new FormData(e.currentTarget);
}
function Assets({ items }: { items: Asset[] }) {
  return (
    <label>
      Stock
      <select name="asset" required>
        {items.map((a) => (
          <option key={a.id} value={a.id}>
            {a.symbol}
          </option>
        ))}
      </select>
    </label>
  );
}
function Performance({ b }: { b: Book }) {
  const series = b.curve;
  const points = series
    .flatMap((p) => [p.comparable, p.benchmark])
    .filter((n): n is number => n != null);
  const max = Math.max(0.01, ...points),
    min = Math.min(-0.01, ...points);
  const [cursor, pick] = useState<number | null>(null);
  const p = series[cursor ?? series.length - 1] ?? series[series.length - 1];
  const line = (k: "comparable" | "benchmark") =>
    series
      .map((v, i) =>
        v[k] == null
          ? ""
          : (!i || series[i - 1][k] == null ? "M" : "L") +
            (8 + (484 * i) / (series.length - 1)) +
            " " +
            (8 + (123 * (max - v[k])) / (max - min)),
      )
      .join(" ");
  return (
    <Panel title="Performance vs NIFTY 50" icon={<ChartSpline size={16} />}>
      {points.length >= 4 ? (
        <>
          <div className="row wrap">
            <strong>{p.day}</strong>
            <span className="blue">Account {p.comparable?.toFixed(2)}%</span>
            <span className="amber">NIFTY {p.benchmark?.toFixed(2)}%</span>
          </div>
          <svg viewBox="0 0 500 144" aria-label="Return comparison" role="img">
            <path
              d={line("benchmark")}
              stroke="#f59e0b"
              strokeWidth={2}
              fill="none"
            />
            <path
              d={line("comparable")}
              stroke="#3b82f6"
              strokeWidth={2.5}
              fill="none"
            />
          </svg>
          <input
            type="range"
            aria-label="Performance date"
            min={0}
            max={series.length - 1}
            value={cursor ?? series.length - 1}
            onChange={(e) => pick(+e.target.value)}
          />
        </>
      ) : (
        <p>
          Comparison needs two marked days and NIFTY closes from the same feed.
        </p>
      )}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Session</th>
              <th>Equity</th>
              <th>Since open</th>
              <th>NIFTY¹</th>
            </tr>
          </thead>
          <tbody>
            {series
              .slice(-30)
              .reverse()
              .map((x) => (
                <tr key={x.day}>
                  <td>{x.day}</td>
                  <td>{rs(x.equity)}</td>
                  <td>{x.performance.toFixed(2)}%</td>
                  <td>
                    {x.benchmark == null ? "—" : x.benchmark.toFixed(2) + "%"}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      <small>
        ¹ Chart and benchmark returns start at the first shared observation.
      </small>
    </Panel>
  );
}
export default function Paper({ page }: { page: string }) {
  const [token, auth] = useState(""),
    [desk, show] = useState<Desk | null>(null),
    [msg, say] = useState(""),
    [busy, lock] = useState(false);
  const [section, tab] = useState(
    page === "paper" ? "Orders" : page === "alerts" ? "Alerts" : "Portfolio",
  );
  const [kind, type] = useState("market"),
    [side, direction] = useState("buy"),
    [filter, status] = useState("All");
  const last = useRef(0);
  const b = desk?.book;
  useEffect(() => {
    if (!token) return;
    let active = true;
    const timer = setInterval(async () => {
      if (busy) return;
      try {
        const next = await api<Desk>("paper", token);
        if (!active) return;
        show(next);
        for (const e of next.book?.messages ?? []) {
          if (
            e.id > last.current &&
            e.channels.includes("browser") &&
            next.book?.controls.browser &&
            "Notification" in window &&
            Notification.permission === "granted"
          )
            new Notification("TradeVision · " + e.kind, {
              body: "Open your paper account for details.",
            });
          last.current = Math.max(e.id, last.current);
        }
      } catch {
        if (active) say("Account refresh failed. Check your session.");
      }
    }, 15000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [token, busy]);
  async function run(work: () => Promise<void>) {
    if (busy) return;
    lock(true);
    say("");
    try {
      await work();
    } catch (e) {
      say(e instanceof Error ? e.message : "Unable to complete request");
    } finally {
      lock(false);
    }
  }
  function send(body: Record<string, unknown>, url = "paper/command") {
    return run(async () => {
      if (body.action === "size") {
        const r = await api<{
          maximum: number;
          reference: number;
          reason: string;
        }>(url, token, "POST", body);
        say(
          "Maximum " +
            r.maximum +
            " shares at " +
            rs(r.reference) +
            " · " +
            r.reason +
            ". Checked again at execution.",
        );
        return;
      }
      const updated = await api<Book>(url, token, "POST", body);
      show((prev) => (prev ? { ...prev, book: updated } : null));
      say("Saved · " + date(updated.updated));
    });
  }
  function login(e: FormEvent<HTMLFormElement>) {
    const f = values(e),
      data = { email: f.get("email"), password: f.get("password") };
    void run(async () => {
      if (f.has("create")) await api("auth/register", "", "POST", data);
      const session = await api<{ access_token: string }>(
        "auth/login",
        "",
        "POST",
        data,
      );
      const d = await api<Desk>("paper", session.access_token);
      last.current = d.book?.messages.at(-1)?.id ?? 0;
      show(d);
      auth(session.access_token);
    });
  }
  const notice = msg && (
    <p role="status" className="notice15">
      {msg}
    </p>
  );
  if (!desk)
    return (
      <div className="paper15 gate15">
        <Panel title="Paper trading account" icon={<Wallet size={18} />}>
          <form onSubmit={login}>
            <label>
              Account email
              <input
                required
                type="email"
                name="email"
                autoComplete="username"
              />
            </label>
            <label>
              Password
              <input
                required
                type="password"
                name="password"
                minLength={12}
                autoComplete="current-password"
              />
            </label>
            <label>
              <input type="checkbox" name="create" /> Create a new account · 12+
              character password
            </label>
            <button className="run15" disabled={busy}>
              Access workspace
            </button>
            {notice}
          </form>
        </Panel>
        <Panel title="Virtual capital only" icon={<ShieldCheck size={17} />}>
          <h3>
            ₹1,00,000 <small>default starting capital</small>
          </h3>
          <p>
            Choose your balance and NSE data source once when opening the
            account. Place virtual orders, review costs and compare returns with
            NIFTY 50.
          </p>
          <p>
            Orders wait for future stored bars. No broker is connected. The Demo
            tab is separate.
          </p>
        </Panel>
      </div>
    );
  const logout = (
    <button
      onClick={() => {
        void api("auth/logout", token, "POST").catch(() => {});
        auth("");
        show(null);
        say("");
      }}
    >
      Sign out
    </button>
  );
  if (!b)
    return (
      <div className="paper15">
        <Panel title="Open a virtual INR account" action={logout}>
          <form
            onSubmit={(e) => {
              const f = values(e);
              void send(
                {
                  capital: Number(f.get("capital")),
                  source: f.get("source") ?? "",
                  frame: f.get("frame"),
                },
                "paper/open",
              );
            }}
          >
            <label>
              Initial balance · INR
              <input
                name="capital"
                required
                type="number"
                min={1}
                max={1e10}
                step=".01"
                defaultValue={100000}
              />
            </label>
            <label>
              Price source
              <select name="source" defaultValue={desk.sources[0]?.name ?? ""}>
                <option value="">Connect later</option>
                {desk.sources.map((s) => (
                  <option key={s.name} value={s.name}>
                    {s.name} · {s.mode}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Execution bars
              <select name="frame">
                <option value="1d">Daily</option>
                <option value="1m">One minute</option>
              </select>
            </label>
            <p>
              These choices are permanent. Ensure your provider supplies NSE
              stock volume and at least 21 prior daily closes for risk checks.
            </p>
            <button className="run15" disabled={busy}>
              Open paper account
            </button>
          </form>
          {notice}
        </Panel>
      </div>
    );
  const c = b.controls,
    positions = Object.values(b.positions);
  const controls = (settings: Settings) =>
    send({ action: "controls", controls: settings });
  function order(e: FormEvent<HTMLFormElement>) {
    const f = values(e);
    const button = (e.nativeEvent as SubmitEvent).submitter;
    void send({
      action: button?.getAttribute("value") ?? "order",
      side,
      kind,
      asset: Number(f.get("asset")),
      qty: Number(f.get("qty")),
      price: Number(f.get("price")) || null,
      stop: Number(f.get("stop")) || null,
      target: Number(f.get("target")) || null,
      note: f.get("note"),
    });
  }
  return (
    <div className="paper15">
      <div className="row wrap">
        <strong className="blue">PAPER ONLY</strong>
        <span>
          {b.source || "No feed"} · {b.frame} ·{" "}
          {desk.sources.find((s) => s.name === b.source)?.mode}
        </span>
        <small>{date(b.updated)}</small>
        <button disabled={busy} onClick={() => send({ action: "refresh" })}>
          <RefreshCw size={14} /> Sync
        </button>
        <button
          className="down"
          disabled={busy}
          onClick={() => controls({ ...c, suspended: !c.suspended })}
        >
          <Pause size={14} />
          {c.suspended ? "Resume trading" : "Suspend trading"}
        </button>
        {logout}
      </div>
      {!b.source && (
        <Panel title="Connect prices">
          {desk.sources.length ? (
            <form
              onSubmit={(e) => {
                const f = values(e);
                void send({ action: "connect", source: f.get("source") });
              }}
            >
              <label>
                NSE source · fixed once connected
                <select name="source">
                  {desk.sources.map((s) => (
                    <option key={s.name} value={s.name}>
                      {s.name} · {s.mode}
                    </option>
                  ))}
                </select>
              </label>
              <button disabled={busy} className="run15">
                Connect feed
              </button>
            </form>
          ) : (
            <p>
              Import NSE daily bars to enable orders. For minute execution,
              import one-minute bars too. Your virtual balance stays in cash
              until a feed is connected.
            </p>
          )}
        </Panel>
      )}
      {b.blocked && (
        <strong className="down">
          {b.blocked} ·{" "}
          {c.suspended
            ? "All execution paused, including stops. Open orders cancelled."
            : "New exposure blocked."}
        </strong>
      )}
      <div className="stats15">
        {Object.entries({
          Equity: b.equity,
          Cash: b.cash,
          Today: b.daily,
          Realised: b.realised,
          Unrealised: b.unrealised,
          "Total costs": b.fees + b.slippage,
        }).map(([label, v]) => (
          <div key={label}>
            <small>{label}</small>
            <strong
              className={
                ["Today", "Realised", "Unrealised"].includes(label)
                  ? tone(v)
                  : ""
              }
            >
              {rs(v)}
            </strong>
          </div>
        ))}
      </div>
      <div className="row wrap">
        {sections.map((k) => (
          <button
            key={k}
            aria-pressed={section === k}
            onClick={() => {
              tab(k);
              say("");
            }}
          >
            {k}
          </button>
        ))}
      </div>
      {notice}
      {section === "Portfolio" && (
        <>
          <div className="columns15">
            <Panel title="Allocation" icon={<Wallet size={16} />}>
              {[
                ...positions.map((p) => ({
                  name: p.symbol,
                  value: p.qty * p.mark,
                })),
                { name: "Cash", value: b.cash },
              ].map((x) => (
                <div key={x.name}>
                  <div className="row">
                    <b>{x.name}</b>
                    <span>{rs(x.value)}</span>
                    <small>{((100 * x.value) / b.equity).toFixed(1)}%</small>
                  </div>
                  <progress max={b.equity} value={x.value} />
                </div>
              ))}
              <p>
                Starting equity {rs(b.capital)} · return{" "}
                {b.performance.toFixed(2)}% · drawdown {b.drawdown.toFixed(2)}%
              </p>
              <small>
                Fees {rs(b.fees)} · slippage {rs(b.slippage)} included in fills
              </small>
            </Panel>
            <Performance b={b} />
          </div>
          {positions.length > 0 && <ExposureMap book={b} />}
          {positions.length > 0 && <StressTest book={b} />}
          <Panel title="Open positions">
            {positions.length ? (
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      {[
                        "Stock",
                        "Qty",
                        "Entry",
                        "Last mark",
                        "P&L",
                        "Sector",
                        "Stop",
                        "Target",
                        "As of",
                      ].map((x) => (
                        <th key={x}>{x}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {positions.map((p) => (
                      <tr key={p.symbol}>
                        <td>{p.symbol}</td>
                        <td>{p.qty}</td>
                        <td>{rs(p.entry)}</td>
                        <td>{rs(p.mark)}</td>
                        <td className={tone(p.qty * p.mark - p.basis)}>
                          {rs(p.qty * p.mark - p.basis)}
                        </td>
                        <td>{p.sector}</td>
                        <td>{rs(p.stop)}</td>
                        <td>{rs(p.target)}</td>
                        <td>{date(p.marked)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty>No open positions.</Empty>
            )}
          </Panel>
          <Panel title="Closed positions · including partial exits">
            {b.orders.some((o) => o.pnl != null) ? (
              b.orders
                .filter((o) => o.pnl != null)
                .reverse()
                .map((o) => (
                  <p key={o.id}>
                    {o.symbol} · {o.qty} × {rs(o.entry)} → {rs(o.fill)} ·{" "}
                    <strong className={tone(o.pnl!)}>{rs(o.pnl)}</strong> ·{" "}
                    {date(o.finished)}
                  </p>
                ))
            ) : (
              <Empty>No exits recorded.</Empty>
            )}
          </Panel>
        </>
      )}
      {section === "Orders" && (
        <div className="columns15">
          <Panel title="Order ticket" icon={<ArrowRightLeft size={16} />}>
            {desk.assets.length ? (
              <form onSubmit={order}>
                <Assets items={desk.assets} />
                <div className="pair15">
                  <label>
                    Side
                    <select
                      value={side}
                      onChange={(e) => {
                        direction(e.target.value);
                        type("market");
                      }}
                    >
                      <option>buy</option>
                      <option>sell</option>
                    </select>
                  </label>
                  <label>
                    Order type
                    <select value={kind} onChange={(e) => type(e.target.value)}>
                      {(side === "buy"
                        ? ["market", "limit"]
                        : ["market", "limit", "stop", "target"]
                      ).map((x) => (
                        <option key={x}>{x}</option>
                      ))}
                    </select>
                  </label>
                </div>
                <label>
                  Shares
                  <input
                    name="qty"
                    type="number"
                    min="1"
                    defaultValue={1}
                    required
                  />
                </label>
                {kind !== "market" && (
                  <label>
                    Order price
                    <input
                      name="price"
                      type="number"
                      min=".01"
                      step=".01"
                      required
                    />
                  </label>
                )}
                {side === "buy" && (
                  <div className="pair15">
                    <label>
                      Stop-loss
                      <input
                        name="stop"
                        type="number"
                        min=".01"
                        step=".01"
                        required
                      />
                    </label>
                    <label>
                      Target · optional
                      <input name="target" type="number" min=".01" step=".01" />
                    </label>
                  </div>
                )}
                <label>
                  Trade thesis
                  <input name="note" maxLength={500} />
                </label>
                <div className="row wrap">
                  {side === "buy" && (
                    <button disabled={busy} value="size">
                      Calculate size
                    </button>
                  )}
                  <button
                    className="run15"
                    disabled={busy || c.suspended}
                    value="order"
                  >
                    Place paper order
                  </button>
                </div>
                <small>
                  Long only · next eligible bar · 1% volume cap. Stops take
                  priority on ambiguous bars. No liquidity means no fill.
                </small>
              </form>
            ) : (
              <Empty>Import NSE equities to place an order.</Empty>
            )}
          </Panel>
          <Panel
            title="Order history"
            action={
              <select
                aria-label="Order status"
                value={filter}
                onChange={(e) => status(e.target.value)}
              >
                {["All", "open", "filled", "rejected", "cancelled"].map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            }
          >
            {!b.orders.length && <Empty>No orders yet.</Empty>}
            {b.orders
              .filter((o) => filter === "All" || filter === o.status)
              .reverse()
              .map((o) => (
                <article key={o.id}>
                  <div className="row wrap">
                    <b>
                      #{o.id} · {o.symbol}
                    </b>
                    <span>
                      {o.side}{" "}
                      {o.version && o.status !== "filled" ? "auto" : o.qty} ·{" "}
                      {o.kind} {o.price ? rs(o.price) : ""}
                    </span>
                    <span className="blue">{o.status}</span>
                    {o.status === "open" && (
                      <button
                        disabled={busy}
                        onClick={() => send({ action: "cancel", id: o.id })}
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                  <small>
                    {date(o.submitted)} {o.reason} {o.note}
                  </small>
                  {o.stop && (
                    <p>
                      Stop {rs(o.stop)} · target {rs(o.target)}
                    </p>
                  )}
                  {o.version && (
                    <small>
                      Model {o.version} · issued {date(o.predicted)}
                    </small>
                  )}
                  {o.fill && (
                    <p>
                      Fill {rs(o.fill)} · fees {rs(o.fee)} · slippage{" "}
                      {rs(o.slippage)}
                      <br />
                      {date(o.bar_start)} → {date(o.bar_end)} · confirmed{" "}
                      {date(o.finished)}
                    </p>
                  )}
                </article>
              ))}
          </Panel>
        </div>
      )}
      {section === "Journal" && (
        <Panel title="Trading journal" icon={<BookOpen size={16} />}>
          <form
            onSubmit={(e) => {
              const form = e.currentTarget,
                f = values(e);
              void send({
                action: "journal",
                order: Number(f.get("order")) || null,
                text: f.get("text"),
              });
              form.reset();
            }}
          >
            <label>
              Link to order
              <select name="order">
                <option value="">General reflection</option>
                {b.orders.map((o) => (
                  <option key={o.id} value={o.id}>
                    #{o.id} {o.symbol} · {o.status}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Journal note
              <input name="text" maxLength={1000} required />
            </label>
            <button disabled={busy} className="run15">
              Save note
            </button>
          </form>
          <JournalReview notes={b.journal} orders={b.orders} />
        </Panel>
      )}
      {section === "Risk & AI" && (
        <div className="columns15">
          <Panel
            title="Risk limits and friction"
            icon={<ShieldCheck size={16} />}
          >
            <form
              onSubmit={(e) => {
                const f = values(e);
                void controls({
                  ...c,
                  ...Object.fromEntries(
                    Object.keys(limits).map((k) => [k, Number(f.get(k))]),
                  ),
                });
              }}
            >
              <div className="pair15">
                {Object.entries(limits).map(([key, label]) => (
                  <label key={key}>
                    {label}
                    <input
                      name={key}
                      type="number"
                      required
                      min={key.endsWith("bp") ? 0 : 0.01}
                      max={
                        key.endsWith("bp")
                          ? 500
                          : key === "volatility_pct"
                            ? 1000
                            : 100
                      }
                      step=".01"
                      defaultValue={c[key as keyof typeof limits]}
                    />
                  </label>
                ))}
              </div>
              <button className="run15" disabled={busy}>
                Save risk settings
              </button>
            </form>
            <p>
              Daily loss locks new entries until the next day. Sector exposure
              includes unclassified stocks in a shared group. Stops can gap.
            </p>
          </Panel>
          <Panel title="AI paper mode">
            <form
              onSubmit={(e) => {
                const f = values(e);
                void controls({
                  ...c,
                  automation: Number(f.get("stock")) || null,
                  horizon: Number(f.get("days")),
                });
              }}
            >
              <label>
                Validated strategy
                <select name="stock" defaultValue={c.automation ?? ""}>
                  <option value="">Disabled</option>
                  {desk.assets
                    .filter((x) => x.ai)
                    .map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.symbol} · frozen ensemble
                      </option>
                    ))}
                </select>
              </label>
              <label>
                Trading sessions
                <select name="days" defaultValue={c.horizon}>
                  {[1, 3, 5, 21].map((n) => (
                    <option key={n}>{n}</option>
                  ))}
                </select>
              </label>
              <button className="run15" disabled={busy}>
                Save automation
              </button>
            </form>
            <p>
              Only fresh, validated bullish setups can queue a virtual limit
              order with a stop and target. Risk limits apply at execution. No
              eligible setup means no trade.
            </p>
            <small>
              Emergency suspension pauses all fills, including exits.
            </small>
          </Panel>
        </div>
      )}
      {section === "Alerts" && (
        <div className="columns15">
          <div>
            <Panel title="Price alerts" icon={<Bell size={16} />}>
              {desk.assets.length > 0 && (
                <form
                  onSubmit={(e) => {
                    const f = values(e);
                    void send({
                      action: "watch",
                      asset: Number(f.get("asset")),
                      kind: f.get("kind"),
                      level: Number(f.get("level")),
                    });
                  }}
                >
                  <Assets items={desk.assets} />
                  <label>
                    Condition
                    <select name="kind">
                      {["Movement", "Breakout", "Support", "Resistance"].map(
                        (k) => (
                          <option key={k}>{k}</option>
                        ),
                      )}
                    </select>
                  </label>
                  <label>
                    Movement % or crossing price · ignored for 20-bar breakout
                    <input
                      type="number"
                      name="level"
                      min=".01"
                      step=".01"
                      defaultValue={1}
                      required
                    />
                  </label>
                  <button className="run15" disabled={busy}>
                    Add rule
                  </button>
                </form>
              )}
              {b.rules.map((r) => (
                <div key={r.id} className="row wrap">
                  {r.symbol} · {r.kind} {r.kind !== "Breakout" && r.level}
                  <button onClick={() => send({ action: "remove", id: r.id })}>
                    Remove
                  </button>
                </div>
              ))}
            </Panel>
            <Panel title="Notification preferences">
              <form
                onSubmit={async (e) => {
                  const f = values(e);
                  if (
                    f.has("browser") &&
                    (!("Notification" in window) ||
                      (await Notification.requestPermission()) !== "granted")
                  ) {
                    say("Browser notifications unavailable or denied.");
                    return;
                  }
                  void controls({
                    ...c,
                    browser: f.has("browser"),
                    telegram: f.has("telegram"),
                    email: f.has("email"),
                  });
                }}
              >
                {(["browser", "telegram", "email"] as const).map((k) => (
                  <label key={k}>
                    <input type="checkbox" name={k} defaultChecked={c[k]} /> {k}
                  </label>
                ))}
                <small>
                  Browser requires an open signed-in tab. Email and Telegram
                  require operator setup for your account. External notices omit
                  financial details.
                </small>
                <button disabled={busy} className="run15">
                  Save preferences
                </button>
              </form>
            </Panel>
          </div>
          <Panel title="Reports and activity">
            <p>
              08:00 IST pre-market · market events during NSE hours · 15:45
              close review · Sunday outlook
            </p>
            {!b.messages.length && (
              <Empty>Waiting for the next event or scheduled report.</Empty>
            )}
            {b.messages
              .slice()
              .reverse()
              .map((e) => (
                <article key={e.id}>
                  <b>{e.kind}</b>
                  <small>{date(e.at)}</small>
                  <p>{e.text}</p>
                  <small>
                    {e.channels
                      .filter((k) => k !== "browser")
                      .map(
                        (k) =>
                          k +
                          " · " +
                          (e.delivery[k] ?? "pending configuration"),
                      )
                      .join(" / ")}
                  </small>
                </article>
              ))}
          </Panel>
        </div>
      )}
    </div>
  );
}

function JournalReview({ notes, orders }: { notes: JournalNote[]; orders: Order[] }) {
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState("all");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const invalid = Boolean(from && to && from > to);
  const rows = reviewNotes(notes, orders, query, scope, from, to);
  const linked = rows.filter(row => row.order != null);
  const count = new Set(linked.map(row => row.order)).size;
  return (
    <section aria-label="Review journal">
      <h4>Review notes</h4>
      <form onSubmit={event => event.preventDefault()}>
        <label>
          Search notes, symbols or order IDs
          <input type="search" value={query} placeholder="e.g. RELIANCE or #12"
            onChange={event => setQuery(event.target.value)} />
        </label>
        <label>
          Note type
          <select value={scope} onChange={event => setScope(event.target.value)}>
            <option value="all">All notes</option>
            <option value="linked">Linked to orders</option>
            <option value="general">General reflections</option>
          </select>
        </label>
        <div className="journal-dates">
          <label>From (IST)
            <input type="date" value={from} onChange={event => setFrom(event.target.value)} />
          </label>
          <label>Through (IST)
            <input type="date" value={to} onChange={event => setTo(event.target.value)} />
          </label>
        </div>
        <button type="button" onClick={() => {
          setQuery("");
          setScope("all");
          setFrom("");
          setTo("");
        }}>
          Clear filters
        </button>
        <button type="button" className="run15" disabled={!rows.length}
          onClick={() => downloadJournal(rows)}>
          Export matching notes (CSV)
        </button>
      </form>
      <small role="status">
        {invalid ? "Choose an end date on or after the start date." : !notes.length ? "Save your first note above." : !rows.length
          ? "No matching notes. Try clearing the filters."
          : `Showing ${rows.length} of ${notes.length} notes · ${count} distinct orders · ${rows.length - linked.length} general reflections`}
      </small>
      {rows.map((note, index) => (
        <article key={note.at + index}>
          <small>
            {date(note.at)} · {note.order == null ? "General reflection" : `#${note.order} ${note.symbol}`}
          </small>
          <p>{note.text}</p>
        </article>
      ))}
    </section>
  );
}

function ExposureMap({ book }: { book: Book }) {
  const [group, setGroup] = useState<"Sector" | "Holding">("Sector");
  const [selected, select] = useState("");
  const groups = exposure(Object.values(book.positions), book.equity, group, book.controls.sector_pct);
  const focus = groups.find(g => g.name === selected) ?? groups[0];
  if (!focus) return null;
  return (
    <Panel title="Portfolio concentration" icon={<ShieldCheck />}>
      <div className="row wrap">
        {(["Sector", "Holding"] as const).map(label => (
          <button key={label} aria-pressed={group === label} onClick={() => {
            setGroup(label);
            select("");
          }}>{label}</button>
        ))}
        {group === "Sector" && <span>Sector cap {book.controls.sector_pct}% · {groups.filter(g => g.over).length} above cap</span>}
      </div>
      <div className="exposure-map">
        {groups.map(g => (
          <button key={g.name} aria-pressed={focus === g} data-over={g.over}
            onClick={() => select(g.name)}
            style={{ backgroundColor: "rgba(" + (g.over ? "236,123,64," : "51,144,229,")
              + (0.09 + Math.min(0.33,(g.weight ?? 0) / 100)) + ")" }}>
            <span>{g.name}</span>
            <strong>{g.weight == null ? "—" : g.weight.toFixed(2) + "%"}</strong>
            {g.over && <span>Above cap</span>}
          </button>
        ))}
      </div>
      <div role="status">
        <b>{focus.name} · {rs(focus.value)}</b>
        {group === "Sector" && <p>{focus.names.join(" · ")}</p>}
        <p>Drop from current marks to lower stops · {rs(focus.downside)}</p>
      </div>
      <small>Weights use total paper equity including cash. More saturated tiles indicate larger weights.
        Stops at or above the mark add zero to the drop. Gaps, fees and liquidity can increase losses.</small>
    </Panel>
  );
}

function StressTest({ book }: { book: Book }) {
  const [shock, setShock] = useState(-5);
  const [selection, select] = useState("");
  const positions = Object.values(book.positions);
  const sectors = [...new Set(positions.map(p => p.sector || "Unclassified"))].sort();
  const sector = sectors.includes(selection) ? selection : "";
  const preview = stress(positions, book.equity, shock, sector);
  return (
    <Panel title="Paper portfolio stress test" icon={<ShieldCheck />}
      action={<button onClick={() => { setShock(0); select(""); }}>Reset to current prices</button>}>
      <div className="stressInputs">
        <label>Apply price change to
          <select value={sector} onChange={event => select(event.target.value)}>
            <option value="">All invested holdings</option>
            {sectors.map(name => <option key={name}>{name}</option>)}
          </select>
        </label>
        <label>Hypothetical move · {shock > 0 ? "+" : ""}{shock}%
          <input type="range" min={-50} max={50} step={0.5} value={shock}
            aria-valuetext={shock + " percent"} onChange={event => setShock(Number(event.target.value))} />
        </label>
      </div>
      <div className="stressReadout" role="status">
        <div>Current equity<strong>{rs(book.equity)}</strong></div>
        <div>Scenario equity<strong>{rs(preview.after)}</strong></div>
        <div>Change<strong className={tone(preview.change)}>{rs(preview.change)}</strong>
          {preview.impact != null && <span>{preview.impact.toFixed(2)}% of equity</span>}
        </div>
        <div>At or below stop<strong>{preview.atStop} of {preview.entries.length}</strong></div>
      </div>
      <details>
        <summary>Inspect affected positions</summary>
        <div className="scroll">
          <table>
            <thead><tr><th>Stock</th><th>Mark</th><th>Scenario</th><th>Value change</th><th>Stop check</th></tr></thead>
            <tbody>{preview.entries.map(row => (
              <tr key={row.symbol}>
                <td>{row.symbol}</td><td>{rs(row.before)}</td><td>{rs(row.after)}</td>
                <td className={tone(row.change)}>{rs(row.change)}</td>
                <td className={row.atStop ? "amber" : ""}>{row.atStop ? "At or below" : "Above"}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </details>
      <small>Uses the latest paper marks. Cash and holdings outside the selection stay unchanged.
        This hypothetical snapshot excludes costs, fills and order execution. No orders are sent.</small>
    </Panel>
  );
}
