"use client";
import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import type { ReleaseReport } from "@/lib/releases";
import { ReleaseCalendar } from "./release-calendar";

export default function StoredCalendar() {
  const [day, select] = useState("");
  const query = useQuery({
    queryKey: ["global","Stored",day,"SPX",90],
    queryFn: async () => {
      const params = new URLSearchParams({mode:"stored", focus:"SPX", window:"90"});
      if (day) params.set("day",day);
      const report = await api<ReleaseReport>("global/report?" + params);
      if (report.demo) throw Error("Expected a stored report.");
      return report;
    },
    staleTime: 60000,
    retry: false,
  });
  return <div className="stack storedCalendar">
    <div className="panel">
      <div className="row wrap">
        <label>Report day in India{" "}
          <input type="date" value={day} min="1980-01-01"
            onChange={e => select(e.target.value)} />
        </label>
        <button className="chip" onClick={() => select("")}>Today</button>
        <button className="chip" disabled={query.isFetching} onClick={() => query.refetch()}>
          <RefreshCw /> Refresh calendar
        </button>
        <Link href="/global" className="more end">Global markets ↗</Link>
      </div>
      <p>Shows what was available by 08:45 IST on the report day, or the current time if earlier.
        Changing the display time zone keeps the same report cutoff.</p>
      {query.isPending && <p role="status">Checking stored announcements…</p>}
      {query.isError && <p role="alert">
        {query.data ? "Refresh failed. Showing the previous response." : "Calendar unavailable."} {query.error.message}
      </p>}
    </div>
    {query.data && !query.data.demo && <ReleaseCalendar report={query.data} />}
  </div>;
}
