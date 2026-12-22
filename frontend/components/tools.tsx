import Account from "./account";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { candles } from "@/lib/mock-data";
import { type Page } from "@/lib/routes";
import { Button } from "./ui/button";
import {
  Panel,
  Empty,
  Select,
  Tabs,
  Delta,
  num,
  type Desk,
  Jump,
} from "./common";
export function Settings({ desk }: { desk: Desk }) {
  const q = useQuery({
    queryKey: ["health"],
    retry: false,
    refetchInterval: 30000,
    queryFn: async () => {
      const r = await fetch("/api/health", {
        cache: "no-store",
        signal: AbortSignal.timeout(9000),
      });
      if (!r.ok && r.status !== 503) throw Error();
      const h = await r.json();
      if (
        typeof h.redis !== "boolean" ||
        typeof h.postgres_vector !== "boolean"
      )
        throw Error();
      return h as { postgres_vector: boolean; redis: boolean };
    },
  });
  const health = q.isError ? undefined : q.data;
  return (
    <div className="stack">
      <Account />
      <Panel title="Appearance">
        <button className="more" onClick={desk.theme}>
          Switch to {desk.light ? "dark" : "light"} mode
        </button>
      </Panel>
      <Panel title="Demo data states">
        <p>Preview how the dashboard handles interrupted or delayed feeds.</p>
        <div className="row wrap">
          {["Loading", "Empty", "Error", "Stale"].map((s) => (
            <button className="chip" key={s} onClick={() => desk.preview(s)}>
              {s}
            </button>
          ))}
        </div>
      </Panel>
      <Panel
        title="System health · live"
        action={
          <button
            className="more"
            disabled={q.isFetching}
            onClick={() => q.refetch()}
          >
            Refresh
          </button>
        }
      >
        {["FastAPI", "PostgreSQL + pgvector", "Redis"].map((s, i) => {
          const ok = [
            q.isPending ? undefined : !q.isError,
            health?.postgres_vector,
            health?.redis,
          ][i];
          return (
            <div key={s} className="quote">
              {s}
              <span className={ok === undefined ? "muted" : ok ? "up" : "down"}>
                {ok === undefined ? "Unknown" : ok ? "Online" : "Offline"}
              </span>
            </div>
          );
        })}
        <p>
          Checks every 30 seconds. Demo data stays available when the local API
          is offline.
        </p>
      </Panel>
    </div>
  );
}
export function Tools({ desk, page }: { desk: Desk; page: Page }) {
  const d = desk.data,
    stocks = d.instruments.filter((a) => a.sector);
  const [symbol, setSymbol] = useState(stocks[0].symbol),
    [value, setValue] = useState(""),
    [side, setSide] = useState("Above"),
    [answer, reply] = useState(""),
    [period, setPeriod] = useState("20"),
    [result, report] = useState("");
  const [orders, setOrders] = useState<
    { symbol: string; qty: number; price: number }[]
  >([]);
  const selected = stocks.find((a) => a.symbol === symbol)!;
  const selector = (
    <Select
      label="Stock"
      value={symbol}
      items={stocks.map((a) => a.symbol)}
      onChange={setSymbol}
    />
  );
  const n = Number(value);
  if (page === "portfolio") {
    const holdings = d.holdings.map(([s, qty, cost]) => ({
      s,
      qty,
      cost,
      price: stocks.find((a) => a.symbol === s)!.price,
    }));
    const total = holdings.reduce((sum, a) => sum + a.qty * a.price, 0),
      basis = holdings.reduce((sum, a) => sum + a.qty * a.cost, 0);
    return (
      <div className="stack">
        <Panel title="Sample portfolio">
          <div className="metrics">
            <div>
              Market value<strong>₹{num(total)}</strong>
            </div>
            <div>
              Unrealised P&L<strong>₹{num(total - basis)}</strong>
              <Delta n={100 * (total / basis - 1)} />
            </div>
          </div>
        </Panel>
        <Panel title="Holdings">
          {holdings.map((a) => (
            <div className="quote wrap" key={a.s}>
              <button onClick={() => desk.open(a.s)}>{a.s}</button>
              <small>
                {a.qty} × ₹{num(a.price)}
              </small>
              <span>₹{num(a.qty * a.price)}</span>
              <Delta n={100 * (a.price / a.cost - 1)} />
            </div>
          ))}
        </Panel>
        <Jump to="paper">Open paper trading</Jump>
      </div>
    );
  }
  if (page === "paper") {
    const cash = d.capital - orders.reduce((s, o) => s + o.price * o.qty, 0);
    return (
      <div className="stack">
        <Panel title="Simulated buy order">
          <p>
            Session only · No broker connection. Leaving this page resets
            orders.
          </p>
          <div className="metrics">
            <div>
              Cash<strong>₹{num(cash)}</strong>
            </div>
            <div>
              Unit price<strong>₹{num(selected.price)}</strong>
            </div>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (n * selected.price <= cash) {
                setOrders([
                  { symbol, qty: n, price: selected.price },
                  ...orders,
                ]);
                setValue("");
              }
            }}
          >
            {selector}
            <input
              type="number"
              min="1"
              required
              placeholder="Quantity"
              aria-label="Quantity"
              value={value}
              onChange={(e) => setValue(e.target.value)}
            />
            <Button disabled={n * selected.price > cash}>Simulate buy</Button>
          </form>
          <p>
            {n * selected.price > cash
              ? "Insufficient cash"
              : "Total ₹" + num(n * selected.price)}
          </p>
        </Panel>
        <Panel title="Paper fills">
          {orders.length ? (
            orders.map((o, i) => (
              <div key={i} className="quote">
                {o.symbol}
                <span>
                  {o.qty} × ₹{num(o.price)}
                </span>
              </div>
            ))
          ) : (
            <Empty>No simulated orders yet.</Empty>
          )}
        </Panel>
      </div>
    );
  }
  if (page === "alerts")
    return (
      <div className="stack">
        <Panel title="Price alerts">
          <p>Checks the demo snapshot only. Rules are stored on this device.</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              desk.setAlerts([
                ...desk.alerts,
                { symbol, price: n, above: side === "Above" },
              ]);
              setValue("");
            }}
          >
            {selector}
            <Select
              label="Condition"
              items={["Above", "Below"]}
              value={side}
              onChange={setSide}
            />
            <input
              type="number"
              min=".01"
              step=".01"
              required
              aria-label="Target price"
              placeholder={"Last ₹" + selected.price}
              value={value}
              onChange={(e) => setValue(e.target.value)}
            />
            <Button>Create alert</Button>
          </form>
        </Panel>
        <Panel title="Saved rules">
          {desk.alerts.length ? (
            desk.alerts.map((a, i) => {
              const price = stocks.find((s) => s.symbol === a.symbol)!.price;
              return (
                <div key={i} className="quote wrap">
                  {a.symbol} {a.above ? "above" : "below"} ₹{a.price}
                  <span>
                    {(a.above ? price > a.price : price < a.price)
                      ? "Triggered"
                      : "Waiting"}
                  </span>
                  <button
                    className="more"
                    onClick={() =>
                      desk.setAlerts(desk.alerts.filter((_, j) => i !== j))
                    }
                  >
                    Remove
                  </button>
                </div>
              );
            })
          ) : (
            <Empty>No saved alerts.</Empty>
          )}
        </Panel>
      </div>
    );
  if (page === "backtesting")
    return (
      <Panel title="Buy and hold · simulation">
        <p>
          Compare first and last closing prices in the selected synthetic daily
          series. Excludes fees and slippage.
        </p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const bars = candles(selected, "1D").slice(-Number(period));
            report(
              symbol +
                " · " +
                period +
                " bars · ₹" +
                num(bars[0].close) +
                " → ₹" +
                num(selected.price) +
                " · " +
                ((selected.price / bars[0].close - 1) * 100).toFixed(2) +
                "%",
            );
          }}
        >
          {selector}
          <Tabs items={["20", "50", "100"]} value={period} set={setPeriod} />
          <Button>Run simulation</Button>
        </form>
        {result ? (
          <p role="status">{result}</p>
        ) : (
          <Empty>Choose a stock and number of daily bars.</Empty>
        )}
      </Panel>
    );
  const ask = (question: string) => {
    const asset = d.instruments.find((a) =>
      question.toLowerCase().includes(a.symbol.toLowerCase()),
    );
    reply(
      asset
        ? asset.symbol +
            " · " +
            num(asset.price) +
            " " +
            asset.unit +
            " · " +
            asset.change +
            "%"
        : /risk/i.test(question)
          ? d.risks[0][0] + " · " + d.risks[0][3]
          : /outlook|market/i.test(question)
            ? d.outlook.summary
            : "Try an exact symbol, market outlook or risk.",
    );
  };
  return (
    <Panel title="Research assistant">
      <p>
        Demo lookup · Responses come from fixed examples. No language model is
        connected.
      </p>
      <div className="row wrap">
        {["Market outlook", "Top risk", "NIFTY 50", "GOLD"].map((s) => (
          <button
            className="chip"
            key={s}
            onClick={() => {
              setValue(s);
              ask(s);
            }}
          >
            {s}
          </button>
        ))}
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(value);
        }}
      >
        <input
          className="grow"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          aria-label="Question"
          required
          placeholder="Ask about a symbol…"
        />
        <Button>Ask</Button>
      </form>
      <p role="status">{answer}</p>
    </Panel>
  );
}
