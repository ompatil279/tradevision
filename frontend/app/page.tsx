"use client";
import { useState } from "react";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import {
  ChartNoAxesCombined,
  RefreshCw,
  Database,
  Server,
  Layers,
  ArrowUpRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";

type Health = {
  status: "ok" | "degraded";
  postgres_vector: boolean;
  redis: boolean;
};
async function probe(): Promise<Health> {
  const res = await fetch("/api/health", {
    cache: "no-store",
    signal: AbortSignal.timeout(9000),
  });
  if (res.status !== 200 && res.status !== 503) throw Error("API unavailable");
  const body = await res.json();
  if (
    typeof body.postgres_vector !== "boolean" ||
    typeof body.redis !== "boolean" ||
    body.status !== (res.ok ? "ok" : "degraded")
  )
    throw Error("Unexpected health response");
  return body;
}
function Overview() {
  const q = useQuery({
    queryKey: ["health"],
    queryFn: probe,
    retry: false,
    refetchInterval: 30000,
  });
  const health = q.isError ? undefined : q.data;
  const state = q.isPending
    ? "Checking services"
    : q.isError
      ? "API unavailable"
      : health?.status === "ok"
        ? "All systems operational"
        : "Service disruption";
  const services = [
    {
      icon: Server,
      name: "FastAPI",
      detail: "Application API",
      ok: q.isPending ? undefined : !q.isError,
    },
    {
      icon: Database,
      name: "PostgreSQL + pgvector",
      detail: "Database and vector search",
      ok: health?.postgres_vector,
    },
    { icon: Layers, name: "Redis", detail: "Cache", ok: health?.redis },
  ];
  return (
    <main className="mx-auto max-w-6xl px-5 sm:px-10">
      <header className="flex items-center justify-between border-b border-white/10 py-6">
        <div className="flex items-center gap-2 text-xl font-semibold tracking-tight">
          <ChartNoAxesCombined className="text-lime-300" size={28} />
          TradeVision AI
        </div>
        <a
          className="flex items-center gap-1 text-sm text-neutral-300 hover:text-lime-300"
          href="https://github.com/ompatil279/tradevision"
        >
          GitHub <ArrowUpRight size={16} />
        </a>
      </header>
      <section className="relative isolate my-8 overflow-hidden rounded-3xl border border-white/10 bg-[#102520] p-7 sm:p-12">
        <svg
          aria-hidden="true"
          viewBox="0 0 520 300"
          className="absolute right-0 bottom-0 -z-10 w-full opacity-15 md:w-[52%] md:opacity-90"
        >
          <defs>
            <linearGradient id="fill" x2="0" y2="1">
              <stop stopColor="#bbff62" stopOpacity=".35" />
              <stop offset="1" stopColor="#bbff62" stopOpacity="0" />
            </linearGradient>
            <pattern
              id="grid"
              width="44"
              height="44"
              patternUnits="userSpaceOnUse"
            >
              <path
                d="M44 0H0V44"
                stroke="#accbb8"
                strokeOpacity=".18"
                fill="none"
              />
            </pattern>
          </defs>
          <rect width="520" height="300" fill="url(#grid)" />
          <path
            d="M0 259L54 218L79 235L129 167L149 187L185 135L235 176L262 151L283 162L338 80L359 101L386 69L414 92L463 33L489 53L530 9V309H0Z"
            fill="url(#fill)"
            stroke="#baff65"
            strokeWidth="2.5"
          />
          <circle cx="463" cy="33" r="13" fill="#bbff6233" />
          <circle cx="463" cy="33" r="5" fill="#bbff62" />
        </svg>
        <p className="font-mono text-xs tracking-widest text-lime-300">
          01 / ARCHITECTURE
        </p>
        <h1 className="mt-5 text-4xl font-semibold tracking-tight sm:text-6xl">
          Market intelligence
        </h1>
        <p className="mt-5 max-w-md leading-7 text-neutral-300">
          Research workspace for Indian equities, indices, commodities and
          global markets. Market feeds and forecasts are planned.
        </p>
      </section>
      <section className="rounded-3xl border border-white/10 bg-[#111817] p-6 sm:p-9">
        <div className="flex flex-wrap items-center justify-between gap-4 pb-6">
          <div>
            <h2 className="text-2xl font-medium tracking-tight">
              System health
            </h2>
            <p
              role="status"
              className={
                health?.status === "ok" ? "text-lime-300" : "text-amber-300"
              }
            >
              {state}
            </p>
          </div>
          <Button
            variant="outline"
            disabled={q.isFetching}
            onClick={() => q.refetch()}
          >
            <RefreshCw
              size={15}
              className={q.isFetching ? "animate-spin" : ""}
            />
            Refresh
          </Button>
        </div>
        {services.map(({ icon: Icon, name, detail, ok }) => (
          <div
            key={name}
            className="flex items-center gap-3 border-t border-white/10 py-5"
          >
            <Icon className="shrink-0 text-neutral-400" size={21} />
            <div>
              <h3>{name}</h3>
              <p className="text-sm text-neutral-400">{detail}</p>
            </div>
            <span
              className={
                "ml-auto flex items-center gap-2 text-sm " +
                (ok === undefined
                  ? "text-neutral-400"
                  : ok
                    ? "text-lime-300"
                    : "text-amber-300")
              }
            >
              <span className="size-2 rounded-full bg-current" />
              {ok === undefined ? "Unknown" : ok ? "Online" : "Offline"}
            </span>
          </div>
        ))}
      </section>
      <footer className="flex justify-between py-6 text-sm text-neutral-400">
        <span>Local development</span>
        <span>Checks every 30 seconds</span>
      </footer>
    </main>
  );
}
export default function Home() {
  const [client] = useState(() => new QueryClient());
  return (
    <QueryClientProvider client={client}>
      <Overview />
    </QueryClientProvider>
  );
}
