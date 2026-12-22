import { useRef, useEffect } from "react";
import { init, use as register } from "echarts/core";
import { BarChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { Snapshot } from "@/lib/mock-data";
register([BarChart, GridComponent, TooltipComponent, CanvasRenderer]);
export default function Flows({ data }: { data: Snapshot }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const chart = init(ref.current!);
    chart.setOption({
      tooltip: { trigger: "axis", confine: true },
      grid: { left: 46, right: 6, top: 14, bottom: 28 },
      xAxis: {
        type: "category",
        data: data.flows.map((f) => f[0]),
        axisLabel: { color: "#8798ae", fontSize: 10 },
      },
      yAxis: {
        type: "value",
        axisLabel: { color: "#8798ae", fontSize: 10 },
        splitLine: { lineStyle: { color: "#8193ad33" } },
      },
      series: ["FII", "DII"].map((name, i) => ({
        name,
        type: "bar",
        itemStyle: { color: i ? "#10b981" : "#3b82f6" },
        data: data.flows.map((f) => f[i + 1]),
      })),
    });
    const obs = new ResizeObserver(() => chart.resize());
    obs.observe(ref.current!);
    return () => {
      obs.disconnect();
      chart.dispose();
    };
  }, [data]);
  const [, f, d] = data.flows.at(-1)!;
  return (
    <>
      <div className="row">
        <span className="blue">FII ₹{f} Cr</span>
        <span className="up">DII ₹{d} Cr</span>
      </div>
      <div ref={ref} style={{ height: 164, overflow: "hidden" }} />
    </>
  );
}
