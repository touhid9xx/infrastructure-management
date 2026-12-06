"use client";

import { useEffect, useMemo, useState } from "react";
import {
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  Title,
  Tooltip,
} from "chart.js";
import { Line } from "react-chartjs-2";

import {
  connectEventStream,
  metricValue,
  parseMetricFrame,
  type MetricFrame,
} from "@/lib/api/stream";
import { cn } from "@/lib/utils";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend);

const SERIES: { capability: string; label: string; color: string }[] = [
  { capability: "net", label: "NET", color: "#6366f1" },
  { capability: "compute", label: "HYP", color: "#8b5cf6" },
  { capability: "san", label: "SAN", color: "#10b981" },
  { capability: "nas", label: "NAS", color: "#f59e0b" },
  { capability: "os", label: "OS", color: "#f43f5e" },
];

interface ChartPoint {
  label: string;
  values: Record<string, number>;
}

const MAX_POINTS = 30;

function frameCapabilities(frame: MetricFrame): string[] {
  if (frame.capabilities && frame.capabilities.length > 0) {
    return frame.capabilities;
  }
  return frame.capability ? [frame.capability] : [];
}

/**
 * Live metrics (F6): SSE frames -> one Chart.js line chart with a dataset
 * per capability. The live indicator reflects EventSource open/error.
 */
export function MetricsPanel() {
  const [capability, setCapability] = useState("");
  const [connected, setConnected] = useState(false);
  const [points, setPoints] = useState<ChartPoint[]>([]);

  useEffect(() => {
    const path = capability
      ? `/api/v1/stream/metrics?capability=${encodeURIComponent(capability)}`
      : "/api/v1/stream/metrics";
    const close = connectEventStream(path, "metrics", parseMetricFrame, {
      onOpen: () => setConnected(true),
      onError: () => setConnected(false),
      onEvent: (frame) => {
        const value = metricValue(frame);
        if (value === null) {
          return;
        }
        const caps = frameCapabilities(frame);
        const label = new Date().toLocaleTimeString([], {
          hour12: false,
          minute: "2-digit",
          second: "2-digit",
        });
        setPoints((previous) => {
          const next = [...previous];
          const last = next[next.length - 1];
          if (last && last.label === label) {
            const merged: ChartPoint = {
              label,
              values: { ...last.values },
            };
            for (const cap of caps) {
              merged.values[cap] = value;
            }
            next[next.length - 1] = merged;
            return next;
          }
          const values: Record<string, number> = {};
          for (const cap of caps) {
            values[cap] = value;
          }
          return [...next, { label, values }].slice(-MAX_POINTS);
        });
      },
    });
    return close;
  }, [capability]);

  const chartData = useMemo(
    () => ({
      labels: points.map((point) => point.label),
      datasets: SERIES.filter(
        (series) => capability === "" || capability === series.capability,
      ).map((series) => ({
        label: series.label,
        data: points.map((point) => point.values[series.capability] ?? null),
        borderColor: series.color,
        backgroundColor: series.color,
        tension: 0.35,
        spanGaps: true,
        pointRadius: 2,
      })),
    }),
    [points, capability],
  );

  return (
    <section aria-label="Live metrics" className="glass rounded-xl p-5">
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <h2 className="font-semibold">Live metrics</h2>
        <span
          data-testid="live-indicator"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground"
        >
          <span
            aria-hidden="true"
            className={cn(
              "size-2.5 rounded-full",
              connected ? "animate-pulse bg-success" : "bg-destructive",
            )}
          />
          {connected ? "Connected" : "Disconnected"}
        </span>
        <label className="ml-auto flex items-center gap-2 text-sm text-muted-foreground">
          Capability
          <select
            aria-label="Metrics capability"
            data-testid="metrics-filter-capability"
            value={capability}
            onChange={(event) => setCapability(event.target.value)}
            className="h-8 rounded-md border border-input bg-background px-2 text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
          >
            <option value="">All</option>
            {SERIES.map((series) => (
              <option key={series.capability} value={series.capability}>
                {series.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div data-testid="metrics-chart" className="relative h-64 w-full">
        <Line
          data={chartData}
          options={{
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            interaction: { mode: "index", intersect: false },
            scales: {
              x: { ticks: { maxTicksLimit: 6 } },
              y: { beginAtZero: true, title: { display: true, text: "value" } },
            },
          }}
        />
      </div>
      {points.length === 0 && (
        <p className="mt-3 text-sm text-muted-foreground">
          Waiting for metric frames from the SSE stream…
        </p>
      )}
    </section>
  );
}
