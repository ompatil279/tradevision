"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type Collection, type Asset } from "@/lib/api";
import { Panel, Empty, Select } from "./common";
import { Button } from "./ui/button";

type Entry = {
  id: number;
  asset_id?: number;
  cash?: string;
  currency?: string;
  name?: string;
  direction?: string;
  threshold?: string;
  quantity?: number;
  price?: string;
  side?: string;
  action?: string;
  entity?: string;
  observed_at: string;
};
export default function Account() {
  const [token, sign] = useState(""),
    [message, say] = useState(""),
    [busy, lock] = useState(false);
  const [resource, set] = useState("watchlists"),
    [query, search] = useState(""),
    [offset, move] = useState(0);
  const [generation, refresh] = useState(0);
  const assets = useQuery({
    queryKey: ["catalog", query],
    queryFn: () =>
      api<Collection<Asset>>("assets?q=" + encodeURIComponent(query)),
    enabled: !!token,
    retry: false,
  });
  const records = useQuery({
    queryKey: ["private", generation, resource, offset],
    queryFn: () =>
      api<Collection<Entry>>(resource + "?limit=10&offset=" + offset, token),
    enabled: !!token,
    retry: false,
    gcTime: 0,
  });
  const wallets = useQuery({
    queryKey: ["wallets", generation],
    queryFn: () => api<Collection<Entry>>("portfolios", token),
    enabled: !!token && resource === "paper-trades",
    retry: false,
    gcTime: 0,
  });
  async function run(fn: () => Promise<void>) {
    lock(true);
    say("");
    try {
      await fn();
      refresh((x) => x + 1);
    } catch (e) {
      say(e instanceof Error ? e.message : "Request failed");
    } finally {
      lock(false);
    }
  }
  const cash = resource === "portfolios",
    trade = resource === "paper-trades",
    audit = resource === "audit-logs";
  return (
    <Panel
      title="Private workspace · API"
      action={
        token ? (
          <button
            className="more"
            onClick={() =>
              run(async () => {
                await api("auth/logout", token, "POST");
                sign("");
                move(0);
              })
            }
          >
            Sign out
          </button>
        ) : null
      }
    >
      <p>
        Separate from the demo. Use imported assets for saved lists, price rules
        and paper trades. Sign in again after leaving Settings.
      </p>
      {!token ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const body = Object.fromEntries(new FormData(form));
            const create =
              (e.nativeEvent as SubmitEvent).submitter?.id === "register";
            run(async () => {
              if (create) await api("auth/register", "", "POST", body);
              const auth = await api<{ access_token: string }>(
                "auth/login",
                "",
                "POST",
                body,
              );
              form.reset();
              sign(auth.access_token);
            });
          }}
        >
          <input
            type="email"
            name="email"
            placeholder="Email"
            aria-label="Account email"
            autoComplete="username"
            required
          />
          <input
            name="password"
            required
            type="password"
            aria-label="Password"
            minLength={12}
            maxLength={128}
            placeholder="Password · 12+ characters"
            autoComplete="current-password"
          />
          <Button disabled={busy}>Sign in</Button>
          <Button disabled={busy} id="register">
            Create account
          </Button>
        </form>
      ) : (
        <>
          <div className="row wrap">
            <Select
              label="Saved records"
              items={[
                "watchlists",
                "portfolios",
                "alerts",
                "paper-trades",
                "audit-logs",
              ]}
              value={resource}
              onChange={(s) => {
                set(s);
                move(0);
                say("");
              }}
            />
            <button onClick={() => refresh((x) => x + 1)}>
              Reload records
            </button>
          </div>
          {!audit && (
            <form
              key={resource}
              onSubmit={(e) => {
                e.preventDefault();
                const fields = Object.fromEntries(
                  new FormData(e.currentTarget),
                );
                run(async () => {
                  await api(
                    resource,
                    token,
                    "POST",
                    fields.quantity
                      ? { ...fields, quantity: Number(fields.quantity) }
                      : fields,
                  );
                  move(0);
                  say("Saved to your account");
                });
              }}
            >
              {!cash && (
                <>
                  <input
                    type="search"
                    value={query}
                    placeholder="Find imported asset"
                    aria-label="Find imported asset"
                    onChange={(e) => search(e.target.value)}
                  />
                  <select required name="asset_id" aria-label="Imported asset">
                    <option value="">Choose asset</option>
                    {assets.data?.items.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.symbol} · #{a.id}
                      </option>
                    ))}
                  </select>
                </>
              )}
              {(cash || resource === "watchlists") && (
                <input
                  required
                  name="name"
                  placeholder="Name"
                  aria-label="Name"
                  maxLength={128}
                />
              )}
              {cash && (
                <>
                  <input
                    required
                    name="currency"
                    pattern="[A-Z]{3}"
                    placeholder="Currency"
                    aria-label="Currency"
                    defaultValue="INR"
                  />
                  <input
                    name="cash"
                    type="number"
                    min="0"
                    step=".01"
                    required
                    placeholder="Starting cash"
                    aria-label="Starting cash"
                  />
                </>
              )}
              {resource === "alerts" && (
                <>
                  <select name="direction" aria-label="Direction">
                    <option>above</option>
                    <option>below</option>
                  </select>
                  <input
                    required
                    name="threshold"
                    type="number"
                    min="0.01"
                    step=".01"
                    placeholder="Threshold"
                    aria-label="Threshold"
                  />
                </>
              )}
              {trade && (
                <>
                  <select
                    required
                    name="portfolio_id"
                    aria-label="Paper portfolio"
                  >
                    <option value="">Choose portfolio</option>
                    {wallets.data?.items.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} · {p.currency} {Number(p.cash)}
                      </option>
                    ))}
                  </select>
                  <select name="side" aria-label="Side">
                    <option>buy</option>
                    <option>sell</option>
                  </select>
                  <input
                    type="number"
                    min="1"
                    name="quantity"
                    required
                    placeholder="Quantity"
                    aria-label="Paper quantity"
                  />
                  <input
                    required
                    name="price"
                    type="number"
                    step=".01"
                    min=".01"
                    placeholder="Simulation price"
                    aria-label="Simulation price"
                  />
                </>
              )}
              <Button disabled={busy}>
                {trade ? "Simulate trade" : "Save"}
              </Button>
            </form>
          )}
          {!cash && !audit && !assets.data?.items.length && (
            <p>
              {assets.isError
                ? "Catalog unavailable"
                : "No matching imported assets. Load a data source or change the search."}
            </p>
          )}
          {records.isError ? (
            <p>{records.error.message}</p>
          ) : records.isPending ? (
            <p>Loading…</p>
          ) : records.data.items.length ? (
            records.data.items.map((r) => (
              <div key={r.id} className="quote wrap">
                <strong>
                  {r.name || r.action || r.side || r.direction} {r.entity}{" "}
                  {r.asset_id ? "· Asset #" + r.asset_id : ""}
                </strong>
                <span>
                  {r.currency}{" "}
                  {r.cash
                    ? Number(r.cash)
                    : r.price
                      ? r.quantity + " × " + Number(r.price)
                      : r.threshold
                        ? Number(r.threshold)
                        : ""}
                </span>
                <small>{new Date(r.observed_at).toLocaleString()}</small>
                {!trade && !audit && (
                  <button
                    className="more"
                    disabled={busy}
                    onClick={() => {
                      if (confirm("Remove this saved record?"))
                        run(async () => {
                          await api(resource + "/" + r.id, token, "DELETE");
                          move(0);
                        });
                    }}
                  >
                    Delete
                  </button>
                )}
              </div>
            ))
          ) : (
            <Empty>No saved records</Empty>
          )}
          <div className="row">
            <button disabled={!offset} onClick={() => move(offset - 10)}>
              Previous
            </button>
            <button
              disabled={!records.data?.next_offset}
              onClick={() => move(offset + 10)}
            >
              Next
            </button>
          </div>
        </>
      )}
      <p role="status">{message}</p>
    </Panel>
  );
}
