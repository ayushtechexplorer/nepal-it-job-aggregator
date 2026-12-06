export default function Pagination({ count, page, pageSize, onPage }) {
  if (!count) return null;
  const totalPages = Math.max(1, Math.ceil(count / pageSize));
  if (totalPages <= 1) {
    return (
      <p className="text-sm text-stone-500">
        {count} result{count === 1 ? "" : "s"}
      </p>
    );
  }
  const pages = [];
  for (let p = 1; p <= totalPages; p += 1) {
    if (p === 1 || p === totalPages || Math.abs(p - page) <= 1) pages.push(p);
    else if (pages[pages.length - 1] !== "…") pages.push("…");
  }
  return (
    <div className="flex flex-wrap items-center gap-2">
      <p className="mr-2 text-sm text-stone-500">
        {count} results · page {page} of {totalPages}
      </p>
      <button
        type="button"
        disabled={page <= 1}
        onClick={() => onPage(page - 1)}
        className="rounded-md border border-stone-200 bg-white px-3 py-1.5 text-sm disabled:opacity-40"
      >
        Previous
      </button>
      {pages.map((p, i) =>
        p === "…" ? (
          <span key={`gap-${i}`} className="px-1 text-sm text-stone-400">
            …
          </span>
        ) : (
          <button
            key={p}
            type="button"
            onClick={() => onPage(p)}
            className={`rounded-md border px-3 py-1.5 text-sm ${
              p === page
                ? "border-green-700 bg-green-600 text-white"
                : "border-stone-200 bg-white text-stone-700"
            }`}
          >
            {p}
          </button>
        ),
      )}
      <button
        type="button"
        disabled={page >= totalPages}
        onClick={() => onPage(page + 1)}
        className="rounded-md border border-stone-200 bg-white px-3 py-1.5 text-sm disabled:opacity-40"
      >
        Next
      </button>
    </div>
  );
}
