"use client";
import { Suspense, useRef, useState, useEffect } from "react";
import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import {
  LayoutDashboard,
  ChartNoAxesCombined,
  Sparkles,
  Network,
  ListFilter,
  Coins,
  Globe2,
  ShieldAlert,
  Newspaper,
  CalendarDays,
  ChartCandlestick,
  Landmark,
  BriefcaseBusiness,
  Wallet,
  FlaskConical,
  Bot,
  History,
  Bell,
  Settings2,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Sun,
  Moon,
  X,
  AlertTriangle,
  LoaderCircle,
} from "lucide-react";
import { routes, pages, url, findPages, type Page } from "@/lib/routes";
import { loadSnapshot } from "@/lib/mock-data";
import { type Desk, type Alert, Empty, Delta, num, Spark } from "./common";
import Global from "./global";
import StoredCalendar from "./stored-calendar";
import News from "./news";
import Equities from "./equities";
import Paper from "./paper";
import Copilot from "./copilot";
import Decisions from "./decisions";
import Forecasts from "./forecasts";
import Replay, { History as IssuedHistory } from "./replay";
import Metals from "./metals";
import Geopolitics from "./geopolitics";
import { Dashboard } from "./dashboard";
import { Research } from "./research";
import { Settings, Tools } from "./tools";

const icons = [
  LayoutDashboard,
  ChartNoAxesCombined,
  Sparkles,
  Network,
  ListFilter,
  Coins,
  Globe2,
  ShieldAlert,
  Newspaper,
  CalendarDays,
  ChartCandlestick,
  Landmark,
  BriefcaseBusiness,
  Wallet,
  FlaskConical,
  Bot,
  History,
  Bell,
  Settings2,
];
const headings: Record<number, string> = {
  0: "Overview",
  5: "Intelligence",
  10: "Analysis",
  12: "Workspace",
  17: "System",
};
function read<T>(key: string, fallback: T): T {
  try {
    return JSON.parse(localStorage.getItem("tv." + key) ?? "null") ?? fallback;
  } catch {
    return fallback;
  }
}
function save(key: string, value: unknown) {
  try {
    localStorage.setItem("tv." + key, JSON.stringify(value));
  } catch {}
}
export default function Terminal({ page }: { page: Page }) {
  const [client] = useState(() => new QueryClient());
  return (
    <QueryClientProvider client={client}>
      {page === "screener" ? (
        <Suspense>
          <SectorWorkspace />
        </Suspense>
      ) : (
        <Workspace page={page} />
      )}
    </QueryClientProvider>
  );
}
function SectorWorkspace() {
  const sector = useSearchParams().get("sector") ?? "";
  return <Workspace key={sector} page="screener" initialSector={sector} />;
}
function Workspace({
  page,
  initialSector = "",
}: {
  page: Page;
  initialSector?: string;
}) {
  const router = useRouter();
  const [mobile, setMobile] = useState(false),
    [compact, collapse] = useState(false),
    [light, setLight] = useState(false),
    [ready, setReady] = useState(false);
  const paperPage = ["portfolio", "paper", "alerts"].includes(page);
  const hasDemoToggle =
    paperPage ||
    page === "calendar" ||
    page === "assistant" ||
    page === "backtesting" ||
    page === "history" ||
    page === "predictions" ||
    page === "screener" ||
    page === "fundamental";
  const [demoSelected, showDemo] = useState(Boolean(initialSector));
  const stored =
    (hasDemoToggle && !demoSelected) ||
    ["global", "news", "geopolitics", "metals", "decisions"].includes(page);
  const [watch, setWatch] = useState<string[]>([]),
    [alerts, setAlerts] = useState<Alert[]>([]),
    [symbol, change] = useState("NIFTY 50");
  const [cursor, highlight] = useState(0);
  const [query, search] = useState(""),
    [mode, preview] = useState("");
  const dialog = useRef<HTMLDialogElement>(null),
    drawer = useRef<HTMLDialogElement>(null);
  const result = useQuery({
    queryKey: ["snapshot"],
    queryFn: loadSnapshot,
    staleTime: 300000,
    retry: 1,
  });
  useEffect(() => {
    document.title = routes[page] + " · TradeVision AI";
    const key = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        dialog.current?.showModal();
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [page]);
  useEffect(() => {
    if (!result.data?.instruments.length) return;
    const data = result.data;
    const frame = requestAnimationFrame(() => {
      setLight(read("light", false));
      collapse(read("compact", false));
      const symbols = data.instruments.map((a) => a.symbol);
      setWatch(read("watch", data.watch).filter((s) => symbols.includes(s)));
      setAlerts(
        read<Alert[]>("alerts", []).filter((a) =>
          data.instruments.some((i) => i.sector && i.symbol === a.symbol),
        ),
      );
      const initial =
        new URLSearchParams(location.search).get("symbol") ||
        read("symbol", "NIFTY 50");
      change(symbols.includes(initial) ? initial : symbols[0]);
      setReady(true);
    });
    return () => cancelAnimationFrame(frame);
  }, [result.data]);
  const toggleTheme = () => {
    save("light", !light);
    setLight(!light);
  };
  const chooseResult = (s: string) => {
    dialog.current?.close();
    search("");
    open(s);
  };
  const open = (s: string) => {
    change(s);
    save("symbol", s);
    if (["dashboard", "technical"].includes(page)) {
      window.history.replaceState(
        null,
        "",
        url(page) + "?symbol=" + encodeURIComponent(s),
      );
      window.scrollTo(0, 0);
    } else router.push("/technical?symbol=" + encodeURIComponent(s));
  };
  const nav = (
    <>
      <div className="brand">
        <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
          <rect width="32" height="32" rx="9" fill="#3B82F6" />
          <path
            d="M6 10h6l5 12 8-15M7 16l4 8"
            fill="none"
            stroke="white"
            strokeWidth="3.2"
            strokeLinejoin="round"
            strokeLinecap="round"
          />
        </svg>
        <span>
          TradeVision <b>AI</b>
        </span>
        {mobile && (
          <button
            className="end"
            title="Close menu"
            onClick={() => drawer.current?.close()}
          >
            <X />
          </button>
        )}
      </div>
      <nav>
        {pages.map((key, i) => {
          const Icon = icons[i];
          return (
            <div key={key}>
              {headings[i] && <small>{headings[i]}</small>}
              <Link
                aria-label={routes[key]}
                title={routes[key]}
                href={url(key)}
                aria-current={key === page ? "page" : undefined}
                onClick={() => drawer.current?.close()}
              >
                <Icon />
                <span>{routes[key]}</span>
              </Link>
            </div>
          );
        })}
      </nav>
    </>
  );
  const d = result.data;
  const stale = Boolean(d && result.isStale && !result.isFetching);
  const desk: Desk | undefined = d
    ? {
        data: d,
        symbol,
        watch,
        toggle: (s) => {
          const list = watch.includes(s)
            ? watch.filter((x) => x !== s)
            : [...watch, s];
          setWatch(list);
          save("watch", list);
        },
        alerts,
        setAlerts: (a) => {
          setAlerts(a);
          save("alerts", a);
        },
        open,
        light,
        theme: toggleTheme,
        preview,
      }
    : undefined;
  const matches =
    d?.instruments.filter((a) =>
      (a.symbol + " " + a.name).toLowerCase().includes(query.trim().toLowerCase()),
    ) ?? [];
  const destinations = findPages(query);
  const symbols = matches.map(item => ({ kind: "symbol" as const, item }));
  const tools = destinations.map(item => ({ kind: "page" as const, item }));
  const choices = query.trim() ? [...symbols, ...tools] : [...tools, ...symbols];
  const active = cursor < choices.length ? cursor : 0;
  function navigate(index: number) {
    const choice = choices[index];
    if (!choice) return;
    if (choice.kind === "symbol") chooseResult(choice.item.symbol);
    else {
      dialog.current?.close();
      router.push(choice.item.href);
    }
  }
  const reset = () => {
    preview("");
    if (result.isError) result.refetch();
  };
  return (
    <div
      className={"app " + (light ? "light " : "") + (compact ? "compact" : "")}
    >
      <aside>{nav}</aside>
      <dialog ref={drawer} className="drawer" onClose={() => setMobile(false)}>
        {mobile && nav}
      </dialog>
      <div className="work">
        <header>
          <button
            className="deskonly"
            title={compact ? "Expand sidebar" : "Collapse sidebar"}
            onClick={() => {
              collapse(!compact);
              save("compact", !compact);
            }}
          >
            {compact ? <PanelLeftOpen /> : <PanelLeftClose />}
          </button>
          <button
            className="mobile"
            title="Open menu"
            onClick={() => {
              setMobile(true);
              drawer.current?.showModal();
            }}
          >
            <Menu />
          </button>
          <h1>{routes[page]}</h1>
          <button
            className="search"
            aria-label="Search instruments and pages"
            onClick={() => dialog.current?.showModal()}
          >
            <Search />
            <span>Tools and markets</span>
            <kbd>Ctrl K</kbd>
          </button>
          {!stored && <span className="badge">Demo data</span>}
          <button title="Toggle theme" onClick={toggleTheme}>
            {light ? <Moon /> : <Sun />}
          </button>
          <Link href="/alerts" className="bell" title="Alerts">
            <Bell />
            {alerts.length > 0 && <i />}
          </Link>
          <Link href="/settings" className="avatar" title="Settings">
            TV
          </Link>
        </header>
        <dialog ref={dialog} className="finder" aria-label="Find a tool or demo instrument"
          onClose={() => { search(""); highlight(0); document.getElementById("market-results")?.scrollTo(0,0); }}>
          <div className="row">
            <Search />
            <input
              autoFocus
              role="combobox"
              aria-label="Search markets"
              aria-autocomplete="list"
              aria-expanded="true"
              aria-controls="market-results"
              aria-activedescendant={choices.length ? "choice-" + active : undefined}
              value={query}
              placeholder="Symbol, company or research tool"
              onChange={e => { search(e.target.value); highlight(0); document.getElementById("market-results")?.scrollTo(0,0); }}
              onKeyDown={e => {
                if (!choices.length || e.nativeEvent.isComposing) return;
                if (e.key === "Enter") {
                  e.preventDefault();
                  navigate(active);
                } else if (e.key === "ArrowUp" || e.key === "ArrowDown") {
                  e.preventDefault();
                  const next = (active + (e.key === "ArrowDown" ? 1 : -1) + choices.length) % choices.length;
                  highlight(next);
                  document.getElementById("choice-" + next)?.scrollIntoView({ block: "nearest" });
                }
              }}
            />
            <button title="Close search" onClick={() => dialog.current?.close()}><X /></button>
          </div>
          <small>↑ ↓ to move · Enter to open · Esc to close</small>
          <div role="listbox" id="market-results" aria-label="Search results">
            {choices.map((choice,i) => (
              <button key={choice.kind === "symbol" ? choice.item.symbol : choice.item.href}
                type="button" className="quote" id={"choice-" + i}
                role="option" aria-selected={active === i} tabIndex={-1}
                onClick={() => navigate(i)}>
                {choice.kind === "symbol" ? <>
                  <b>{choice.item.symbol}</b>
                  <small>Demo · {choice.item.name}</small>
                  <Delta n={choice.item.change} />
                </> : <>
                  <b>{choice.item.name}</b>
                  <small>Page ↗</small>
                </>}
              </button>
            ))}
          </div>
          {!choices.length && <Empty>No matching tools or instruments.</Empty>}
        </dialog>
        <main>
          {hasDemoToggle && (
            <div className="row wrap">
              <button
                className={demoSelected ? "" : "blue"}
                aria-pressed={!demoSelected}
                onClick={() => showDemo(false)}
              >
                {paperPage
                  ? "Paper account"
                  : page === "calendar"
                    ? "Stored releases"
                  : page === "assistant"
                    ? "Copilot"
                    : page === "backtesting"
                      ? "Validation"
                      : page === "history"
                        ? "Issued forecasts"
                        : page === "predictions"
                          ? "Experiments"
                          : "Stored filings"}
              </button>
              <button
                className={demoSelected ? "blue" : ""}
                aria-pressed={demoSelected}
                onClick={() => showDemo(true)}
              >
                Demo
              </button>
            </div>
          )}
          {hasDemoToggle && !demoSelected ? (
            paperPage ? (
              <Paper page={page} />
            ) : page === "calendar" ? (
              <StoredCalendar />
            ) : page === "assistant" ? (
              <Copilot />
            ) : page === "backtesting" ? (
              <Replay />
            ) : page === "history" ? (
              <IssuedHistory />
            ) : page === "predictions" ? (
              <Forecasts />
            ) : (
              <Equities page={page} />
            )
          ) : page === "decisions" ? (
            <Decisions />
          ) : page === "global" ? (
            <Global />
          ) : page === "news" ? (
            <News />
          ) : page === "metals" ? (
            <Metals />
          ) : page === "geopolitics" ? (
            <Geopolitics />
          ) : (
            <>
              {(mode || stale) && (
                <div className="notice">
                  <AlertTriangle />
                  {mode === "Stale" || !mode
                    ? "Stale data · Showing the last available snapshot"
                    : mode + " preview"}
                  <button
                    className="end"
                    onClick={mode ? reset : () => result.refetch()}
                  >
                    {mode ? "Exit preview" : "Refresh"}
                  </button>
                </div>
              )}
              {(result.isError && !d) || mode === "Error" ? (
                <div role="alert" className="empty">
                  Market snapshot unavailable.
                  <button className="chip" onClick={reset}>
                    Retry
                  </button>
                </div>
              ) : mode === "Empty" || d?.instruments.length === 0 ? (
                <Empty>No market data available.</Empty>
              ) : !desk || !d || !ready || mode === "Loading" ? (
                <div role="status" className="skeleton panel">
                  <LoaderCircle className="animate-spin" /> Loading workspace…
                </div>
              ) : (
                <>
                  <div className="ticker" aria-label="Market ticker">
                    {d.instruments.slice(0, 6).map((a) => (
                      <button
                        key={a.symbol}
                        onClick={() => open(a.symbol)}
                        aria-label={"Chart " + a.symbol}
                      >
                        <span>{a.symbol}</span>
                        <strong>{num(a.price)}</strong>
                        <Delta n={a.change} />
                        <Spark item={a} />
                      </button>
                    ))}
                  </div>
                  <div className="snapshot">
                    <span>
                      {page === "dashboard" || mode === "Stale"
                        ? "Market overview"
                        : routes[page]}
                    </span>
                    <small>Sample · {d.asOf}</small>
                  </div>
                  {page === "dashboard" || mode === "Stale" ? (
                    <Dashboard desk={desk} />
                  ) : page === "settings" ? (
                    <Settings desk={desk} />
                  ) : [
                      "portfolio",
                      "paper",
                      "alerts",
                      "assistant",
                      "backtesting",
                    ].includes(page) ? (
                    <Tools desk={desk} page={page} />
                  ) : (
                    <Research
                      page={page}
                      desk={desk}
                      initialSector={initialSector}
                    />
                  )}
                </>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
