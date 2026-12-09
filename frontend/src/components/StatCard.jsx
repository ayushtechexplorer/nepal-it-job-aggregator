import { Link } from "react-router-dom";
import { useAnimatedNumber } from "../hooks";
import { Skeleton } from "./ui";

/** Clickable dashboard stat: navigates to the matching filtered page.
    Numbers count up on change; `to` is a route (string) or undefined
    for a non-clickable card. */
export default function StatCard({ icon: Icon, label, value, sub, to, loading }) {
  const numeric = typeof value === "number";
  const animated = useAnimatedNumber(numeric ? value : 0);
  const shown = loading ? null : numeric ? animated.toLocaleString() : value;

  const inner = (
    <>
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm font-medium text-muted">{label}</p>
        {Icon && (
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-soft text-accent-ink">
            <Icon className="h-4 w-4" />
          </span>
        )}
      </div>
      {loading ? (
        <Skeleton className="mt-2 h-8 w-20" />
      ) : (
        <p className="mt-1 text-2xl font-bold tracking-tight text-ink tabular-nums">
          {shown}
        </p>
      )}
      {sub && <p className="mt-0.5 truncate text-xs text-muted">{sub}</p>}
    </>
  );

  const cls =
    "block rounded-xl border border-line bg-surface p-4 shadow-sm transition-all duration-200 " +
    (to
      ? "hover:-translate-y-0.5 hover:border-accent/50 hover:shadow-md focus-visible:outline-2"
      : "");

  if (to) {
    return (
      <Link to={to} className={cls} aria-label={`${label}: ${shown ?? ""}`}>
        {inner}
      </Link>
    );
  }
  return <div className={cls}>{inner}</div>;
}
