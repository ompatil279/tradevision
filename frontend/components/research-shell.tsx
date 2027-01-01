"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { GitCompareArrows, ChartNoAxesCombined, Database, Landmark, Layers, Moon, Sun } from "lucide-react";

const sections = [
  ["/explore", "Explorer", ChartNoAxesCombined],
  ["/compare", "Compare", GitCompareArrows],
  ["/flows", "FII / DII", Landmark],
  ["/options", "Options", Layers],
  ["/data", "Sources", Database],
] as const;

export default function ResearchShell({ children, page = "" }: { children: ReactNode; page?: string }) {
  const current = usePathname();
  const [light, setLight] = useState(false);
  useEffect(() => {
    const sync = () => {
      try { setLight(localStorage.getItem("tv.light") === "true"); } catch {}
    };
    const frame = requestAnimationFrame(sync);
    window.addEventListener("storage",sync);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("storage",sync);
    };
  },[]);
  function toggle() {
    setLight(!light);
    try { localStorage.setItem("tv.light",String(!light)); } catch {}
  }
  return (
    <div className={["app","explorer",page,light ? "light" : ""].join(" ")}>
      <main>
        <nav className="researchNav" aria-label="Research pages">
          <Link href="/" className="researchBrand" aria-label="Return to dashboard">
            <ChartNoAxesCombined /> TradeVision AI
          </Link>
          <div>
            {sections.map(([href,label,Icon]) => (
              <Link key={href} href={href} aria-current={current === href ? "page" : undefined}>
                <Icon /> {label}
              </Link>
            ))}
          </div>
          <button onClick={toggle} aria-label={light ? "Use dark theme" : "Use light theme"}>
            {light ? <Moon /> : <Sun />}
          </button>
        </nav>
        {children}
      </main>
    </div>
  );
}
