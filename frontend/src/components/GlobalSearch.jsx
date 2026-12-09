import { Search as SearchIcon, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useDebounce } from "../hooks";

/** Global search: debounced suggestions from the real search API,
    keyboard navigation (↑ ↓ Enter Esc), click a suggestion to open
    the job, submit to go to the search page. */
export default function GlobalSearch() {
  const [value, setValue] = useState("");
  const [results, setResults] = useState([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [loading, setLoading] = useState(false);
  const debounced = useDebounce(value, 300);
  const navigate = useNavigate();
  const boxRef = useRef(null);

  useEffect(() => {
    if (debounced.trim().length < 2) {
      setResults([]);
      setOpen(false);
      return;
    }
    let alive = true;
    setLoading(true);
    api
      .searchJobs(debounced.trim(), { page_size: 5 })
      .then((data) => {
        if (!alive) return;
        setResults(data.results || []);
        setOpen(true);
        setActive(-1);
      })
      .catch(() => alive && setResults([]))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [debounced]);

  useEffect(() => {
    const onClick = (e) => {
      if (boxRef.current && !boxRef.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  const goTo = (job) => {
    setOpen(false);
    setValue("");
    navigate(`/jobs/${job.id}`);
  };

  const submit = (e) => {
    e.preventDefault();
    if (active >= 0 && results[active]) {
      goTo(results[active]);
      return;
    }
    if (value.trim()) {
      navigate(`/search?q=${encodeURIComponent(value.trim())}`);
    }
    setOpen(false);
  };

  const onKeyDown = (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((a) => Math.min(results.length - 1, a + 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(-1, a - 1));
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div ref={boxRef} className="relative w-full">
      <form onSubmit={submit} role="search">
        <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
        <input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onFocus={() => results.length > 0 && setOpen(true)}
          onKeyDown={onKeyDown}
          placeholder="Search jobs, companies, skills…"
          aria-label="Global search"
          aria-expanded={open}
          aria-activedescendant={active >= 0 ? `gs-${results[active]?.id}` : undefined}
          className="w-full rounded-lg border border-line bg-surface-2 py-2 pl-10 pr-9 text-sm text-ink outline-none transition-colors placeholder:text-muted focus:border-accent focus:bg-surface focus:ring-2 focus:ring-accent/20"
        />
        {value && (
          <button
            type="button"
            onClick={() => {
              setValue("");
              setResults([]);
              setOpen(false);
            }}
            aria-label="Clear search"
            className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-muted hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </form>

      {open && (
        <div className="anim-dropdown absolute inset-x-0 top-full z-50 mt-2 overflow-hidden rounded-xl border border-line bg-surface shadow-xl">
          {loading ? (
            <p className="px-4 py-3 text-sm text-muted">Searching…</p>
          ) : results.length === 0 ? (
            <p className="px-4 py-3 text-sm text-muted">
              No matches — press Enter to search the full list.
            </p>
          ) : (
            <ul role="listbox">
              {results.map((job, i) => (
                <li key={job.id} id={`gs-${job.id}`} role="option" aria-selected={i === active}>
                  <button
                    type="button"
                    onMouseDown={(e) => {
                      e.preventDefault();
                      goTo(job);
                    }}
                    onMouseEnter={() => setActive(i)}
                    className={`flex w-full items-start justify-between gap-3 px-4 py-2.5 text-left text-sm ${
                      i === active ? "bg-accent-soft" : ""
                    }`}
                  >
                    <span className="min-w-0">
                      <span className="block truncate font-medium text-ink">
                        {job.title}
                      </span>
                      <span className="block truncate text-xs text-muted">
                        {job.company_name} · {job.location || "Location not specified"}
                      </span>
                    </span>
                    <span className="shrink-0 text-xs text-muted">
                      {job.source_name}
                    </span>
                  </button>
                </li>
              ))}
              <li className="border-t border-line">
                <button
                  type="button"
                  onMouseDown={(e) => {
                    e.preventDefault();
                    submit(e);
                  }}
                  className="w-full px-4 py-2.5 text-left text-sm font-medium text-accent-ink hover:bg-accent-soft"
                >
                  See all results for “{value.trim()}” →
                </button>
              </li>
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
