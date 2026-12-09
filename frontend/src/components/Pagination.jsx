export default function Pagination({ count, page, pageSize, onPage }) {
  if (!count) return null;
  const totalPages = Math.max(1, Math.ceil(count / pageSize));
  if (totalPages <= 1) {
    return (
      <p className="text-sm text-muted">
        {count} result{count === 1 ? "" : "s"}
      </p>
    );
  }
  const pages = [];
  for (let p = 1; p <= totalPages; p += 1) {
    if (p === 1 || p === totalPages || Math.abs(p - page) <= 1) pages.push(p);
    else if (pages[pages.length - 1] !== "…") pages.push("…");
  }
  const btn =
    "rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink-2 transition-colors hover:border-accent hover:text-accent-ink disabled:cursor-not-allowed disabled:opacity-40";
  return (
    <div className="flex flex-wrap items-center gap-2">
      <p className="mr-2 text-sm text-muted">
        {count} results · page {page} of {totalPages}
      </p>
      <button type="button" disabled={page <= 1} onClick={() => onPage(page - 1)} className={btn}>
        Previous
      </button>
      {pages.map((p, i) =>
        p === "…" ? (
          <span key={`gap-${i}`} className="px-1 text-sm text-muted">
            …
          </span>
        ) : (
          <button
            key={p}
            type="button"
            onClick={() => onPage(p)}
            aria-current={p === page ? "page" : undefined}
            className={`rounded-lg border px-3 py-1.5 text-sm transition-colors ${
              p === page
                ? "border-emerald-700 bg-emerald-600 font-medium text-white"
                : "border-line bg-surface text-ink-2 hover:border-accent hover:text-accent-ink"
            }`}
          >
            {p}
          </button>
        ),
      )}
      <button type="button" disabled={page >= totalPages} onClick={() => onPage(page + 1)} className={btn}>
        Next
      </button>
    </div>
  );
}
