import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BarChart3 } from "lucide-react";
import { useTheme } from "../context/ThemeContext";

/* All charts aggregate REAL jobs fetched from the API. Nothing here
   invents data: an empty bucket is shown as zero, an empty chart shows
   an honest empty state. */

const EMERALD_SCALE = ["#059669", "#10b981", "#34d399", "#047857", "#6ee7b7", "#a7f3d0"];
const NEUTRAL_SCALE = ["#059669", "#0d9488", "#78716c", "#a8a29e", "#34d399", "#065f46", "#10b981", "#57534e"];

export function useChartPalette() {
  const { theme } = useTheme();
  const dark = theme === "dark";
  return {
    dark,
    grid: dark ? "#2a2e33" : "#e4e6e4",
    tick: dark ? "#9aa09d" : "#6f7470",
    tooltipBg: dark ? "#1f2329" : "#ffffff",
    tooltipBorder: dark ? "#2a2e33" : "#e4e6e4",
    tooltipText: dark ? "#f2f4f3" : "#1b1e1c",
    bar: dark ? "#34d399" : "#059669",
    barSoft: dark ? "#10b981" : "#047857",
  };
}

/** Recharts needs a ResizeObserver for ResponsiveContainer; jsdom has
    none, so fall back to a fixed-size chart there (verification only). */
export function ChartShell({ height = 260, children }) {
  if (typeof ResizeObserver === "undefined") {
    return (
      <div style={{ width: 600, height }} className="max-w-full overflow-hidden">
        {children}
      </div>
    );
  }
  return (
    <ResponsiveContainer width="100%" height={height}>
      {children}
    </ResponsiveContainer>
  );
}

export function ChartCard({ title, subtitle, actions, children, empty }) {
  return (
    <section className="rounded-xl border border-line bg-surface p-5 shadow-sm">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-ink">{title}</h3>
          {subtitle && <p className="mt-0.5 text-xs text-muted">{subtitle}</p>}
        </div>
        {actions}
      </div>
      {empty ? (
        <div className="flex h-[220px] flex-col items-center justify-center gap-2 text-center">
          <BarChart3 className="h-6 w-6 text-muted" />
          <p className="text-sm text-muted">No data for this chart yet.</p>
        </div>
      ) : (
        children
      )}
    </section>
  );
}

function tooltipStyle(p) {
  return {
    backgroundColor: p.tooltipBg,
    border: `1px solid ${p.tooltipBorder}`,
    borderRadius: 8,
    fontSize: 12,
    color: p.tooltipText,
    boxShadow: "0 8px 24px rgba(0,0,0,0.12)",
  };
}

/** Jobs collected per day for the last `days` days (zeros are real). */
export function aggregateOverTime(jobs, days) {
  const buckets = new Map();
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  for (let i = days - 1; i >= 0; i -= 1) {
    const d = new Date(today);
    d.setDate(d.getDate() - i);
    buckets.set(d.toDateString(), { key: d.toDateString(), label: d.toLocaleDateString(undefined, { month: "short", day: "numeric" }), count: 0 });
  }
  jobs.forEach((job) => {
    if (!job.collected_at) return;
    const d = new Date(job.collected_at);
    d.setHours(0, 0, 0, 0);
    const bucket = buckets.get(d.toDateString());
    if (bucket) bucket.count += 1;
  });
  return [...buckets.values()];
}

/** Count jobs by a field, sorted desc, top `limit` (+ "Other"). */
export function aggregateCount(jobs, pick, limit = 8) {
  const counts = new Map();
  jobs.forEach((job) => {
    const name = pick(job) || "Not specified";
    counts.set(name, (counts.get(name) || 0) + 1);
  });
  const sorted = [...counts.entries()]
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value);
  if (sorted.length <= limit) return sorted;
  const top = sorted.slice(0, limit);
  const rest = sorted.slice(limit).reduce((sum, r) => sum + r.value, 0);
  return [...top, { name: "Other", value: rest }];
}

export function JobsOverTimeChart({ jobs, days }) {
  const p = useChartPalette();
  const data = aggregateOverTime(jobs, days);
  return (
    <ChartShell height={260}>
      <BarChart data={data} margin={{ top: 4, right: 8, bottom: 0, left: -18 }}>
        <CartesianGrid stroke={p.grid} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="label" tick={{ fill: p.tick, fontSize: 11 }} tickLine={false} axisLine={{ stroke: p.grid }} interval="preserveStartEnd" />
        <YAxis allowDecimals={false} tick={{ fill: p.tick, fontSize: 11 }} tickLine={false} axisLine={false} />
        <Tooltip contentStyle={tooltipStyle(p)} cursor={{ fill: p.dark ? "#ffffff10" : "#00000008" }} />
        <Bar dataKey="count" name="Jobs collected" fill={p.bar} radius={[4, 4, 0, 0]} maxBarSize={36} />
      </BarChart>
    </ChartShell>
  );
}

export function CategoryPie({ jobs }) {
  const p = useChartPalette();
  const data = aggregateCount(jobs, (j) => j.job_category, 5);
  return (
    <ChartShell height={260}>
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={88} innerRadius={52} paddingAngle={2} strokeWidth={0}>
          {data.map((entry, i) => (
            <Cell key={entry.name} fill={EMERALD_SCALE[i % EMERALD_SCALE.length]} />
          ))}
        </Pie>
        <Tooltip contentStyle={tooltipStyle(p)} />
        <Legend formatter={(value) => <span style={{ color: p.tooltipText, fontSize: 12 }}>{value}</span>} />
      </PieChart>
    </ChartShell>
  );
}

export function SourceBars({ jobs }) {
  const p = useChartPalette();
  const data = aggregateCount(jobs, (j) => j.source_name, 8);
  return (
    <ChartShell height={260}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, bottom: 0, left: 8 }}>
        <CartesianGrid stroke={p.grid} strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" allowDecimals={false} tick={{ fill: p.tick, fontSize: 11 }} tickLine={false} axisLine={{ stroke: p.grid }} />
        <YAxis type="category" dataKey="name" width={110} tick={{ fill: p.tick, fontSize: 11 }} tickLine={false} axisLine={false} />
        <Tooltip contentStyle={tooltipStyle(p)} cursor={{ fill: p.dark ? "#ffffff10" : "#00000008" }} />
        <Bar dataKey="value" name="Jobs" fill={p.bar} radius={[0, 4, 4, 0]} maxBarSize={22} />
      </BarChart>
    </ChartShell>
  );
}

export function LocationBars({ jobs }) {
  const p = useChartPalette();
  const data = aggregateCount(jobs, (j) => j.location, 8);
  return (
    <ChartShell height={260}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, bottom: 0, left: 8 }}>
        <CartesianGrid stroke={p.grid} strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" allowDecimals={false} tick={{ fill: p.tick, fontSize: 11 }} tickLine={false} axisLine={{ stroke: p.grid }} />
        <YAxis type="category" dataKey="name" width={110} tick={{ fill: p.tick, fontSize: 11 }} tickLine={false} axisLine={false} />
        <Tooltip contentStyle={tooltipStyle(p)} cursor={{ fill: p.dark ? "#ffffff10" : "#00000008" }} />
        <Bar dataKey="value" name="Jobs" fill={p.barSoft} radius={[0, 4, 4, 0]} maxBarSize={22} />
      </BarChart>
    </ChartShell>
  );
}

export function ExperienceBars({ jobs }) {
  const p = useChartPalette();
  const data = aggregateCount(jobs, (j) => j.experience_level, 8);
  return (
    <ChartShell height={260}>
      <BarChart data={data} margin={{ top: 4, right: 8, bottom: 0, left: -18 }}>
        <CartesianGrid stroke={p.grid} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="name" tick={{ fill: p.tick, fontSize: 11 }} tickLine={false} axisLine={{ stroke: p.grid }} interval={0} angle={-18} textAnchor="end" height={44} />
        <YAxis allowDecimals={false} tick={{ fill: p.tick, fontSize: 11 }} tickLine={false} axisLine={false} />
        <Tooltip contentStyle={tooltipStyle(p)} cursor={{ fill: p.dark ? "#ffffff10" : "#00000008" }} />
        <Bar dataKey="value" name="Jobs" fill={p.bar} radius={[4, 4, 0, 0]} maxBarSize={36}>
          {data.map((entry, i) => (
            <Cell key={entry.name} fill={NEUTRAL_SCALE[i % NEUTRAL_SCALE.length]} />
          ))}
        </Bar>
      </BarChart>
    </ChartShell>
  );
}
