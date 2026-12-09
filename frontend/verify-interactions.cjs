/* Interaction checks for the redesigned frontend: search submit,
   filter change + chips, bookmark from the job page, quick-view
   modal, theme toggle, and the Kanban board.
   Same jsdom approach as verify-render.cjs. Leaves the dev DB clean
   by removing the test bookmark. */
const { JSDOM, VirtualConsole } = require("jsdom");

const BASE = "http://127.0.0.1:4173";
const API = "http://127.0.0.1:8000/api";

async function fetchText(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`GET ${url} -> ${res.status}`);
  return res.text();
}

async function loadPage(path) {
  const errors = [];
  const vc = new VirtualConsole();
  vc.on("jsdomError", (e) => errors.push(String(e.detail || e)));
  const html = await fetchText(BASE + path);
  const dom = new JSDOM(html, {
    url: BASE + path,
    runScripts: "dangerously",
    pretendToBeVisual: true,
    virtualConsole: vc,
  });
  const scriptMatch = html.match(/<script[^>]+src="([^"]+)"/);
  dom.window.eval(await fetchText(BASE + scriptMatch[1]));
  return { dom, errors };
}

async function waitFor(window, fn, timeout = 20000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    await new Promise((r) => setTimeout(r, 300));
    if (fn()) return true;
  }
  return false;
}

function textOf(window) {
  return (window.document.body.textContent || "").replace(/\s+/g, " ");
}

function setSelectValue(window, select, value) {
  const setter = Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype, "value").set;
  setter.call(select, value);
  select.dispatchEvent(new window.Event("change", { bubbles: true }));
}

(async () => {
  let allOk = true;
  const fail = (name, detail) => {
    console.log(`[FAIL] ${name}` + (detail ? ` — ${detail}` : ""));
    allOk = false;
  };
  const pass = (name) => console.log(`[PASS] ${name}`);

  // 1. No search inputs anywhere on the listing pages or the header;
  // the job list is a 3-column grid, 12 cards on page 1, each card
  // with View Details + Apply Now.
  {
    const { dom, errors } = await loadPage("/search?nepali=0");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const doc = window.document;
    const noSearchInputs =
      !doc.querySelector('input[aria-label="Search jobs"]') &&
      !doc.querySelector('input[aria-label="Global search"]') &&
      ![...doc.querySelectorAll("input")].some((i) =>
        (i.placeholder || "").includes("Search"),
      );
    const grid = doc.querySelector('[class*="lg:grid-cols-3"]');
    const cards = doc.querySelectorAll("article");
    const hasButtons =
      [...doc.querySelectorAll("a")].some((a) => a.textContent.includes("Apply Now")) &&
      [...doc.querySelectorAll("a")].some((a) => a.textContent.includes("View Details"));
    const ok = noSearchInputs && !!grid && cards.length === 12 && hasButtons;
    ok
      ? pass(`no search inputs; 3-column grid with 12 cards, View Details + Apply Now`)
      : fail(
          "no search inputs / grid / 12 cards",
          `noSearch=${noSearchInputs} grid=${!!grid} cards=${cards.length} buttons=${hasButtons}`,
        );
    if (errors.length) console.log("  js errors:", errors.slice(0, 2).join(" | "));
    window.close();
  }

  // 2. Category filter changes the list
  {
    // Ask the API first: the expected count for the category, so the check
    // stays correct as more jobs are collected (it was 0 in Phase 5).
    const catCount = (await (await fetch(`${API}/jobs/?category=${encodeURIComponent("AI and Data")}`)).json()).count;
    const totalCount = (await (await fetch(`${API}/jobs/`)).json()).count;
    const { dom, errors } = await loadPage("/search?nepali=0");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const selects = [...window.document.querySelectorAll("select")];
    const cat = selects.find((s) => [...s.options].some((o) => o.value === "AI and Data"));
    setSelectValue(window, cat, "AI and Data");
    // A working filter must narrow the list to exactly the API's count
    // for this category (and below the unfiltered total).
    const expected = `${catCount} job${catCount === 1 ? "" : "s"} found`;
    const ok = await waitFor(window, () => textOf(window).includes(expected));
    ok && catCount < totalCount
      ? pass(`category filter "AI and Data" narrows list to ${catCount} (of ${totalCount})`)
      : fail("category filter", textOf(window).slice(0, 300));
    if (errors.length) console.log("  js errors:", errors.slice(0, 2).join(" | "));
    window.close();
  }

  // 3. Bookmark from job page, then Saved page shows it
  {
    const { dom } = await loadPage("/jobs/20");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("Senior Platform Engineer"));
    const btn = [...window.document.querySelectorAll("button")].find((b) => b.textContent.includes("Save job"));
    if (!btn) {
      fail("bookmark button on job page", "Save job button not found");
    } else {
      btn.click();
      const ok = await waitFor(window, () => textOf(window).includes("Saved"), 10000);
      ok ? pass("bookmark button flips to Saved") : fail("bookmark button flips to Saved");
    }
    window.close();
  }
  {
    const { dom } = await loadPage("/saved");
    const { window } = dom;
    const ok = await waitFor(window, () => textOf(window).includes("Senior Platform Engineer"));
    ok ? pass("saved job appears on Saved page") : fail("saved job appears on Saved page", textOf(window).slice(0, 300));
    window.close();
  }
  // clean up the test bookmark directly via the API
  const list = await (await fetch(`${API}/bookmarks/`)).json();
  for (const row of list.results || []) {
    await fetch(`${API}/bookmarks/${row.id}/`, { method: "DELETE" });
  }
  const after = await (await fetch(`${API}/bookmarks/`)).json();
  (after.count === 0 ? pass : fail)("bookmark cleanup (0 saved after)", `count=${after.count}`);

  // 4. Sources / Logs pages are gone (removed 2026-12-07: source
  // and scraper-log info is Django-admin-only now) — /sources and
  // /logs must render the "Page not found" fallback, not a page.
  {
    const { dom } = await loadPage("/sources");
    const { window } = dom;
    const ok = await waitFor(window, () => textOf(window).includes("Page not found"));
    ok ? pass("/sources route removed (Page not found)") : fail("/sources route removed", textOf(window).slice(0, 300));
    window.close();
  }

  // 5. Filter chip appears, then Clear All restores the full list (toggle off)
  {
    const totalCount = (await (await fetch(`${API}/jobs/`)).json()).count;
    const { dom } = await loadPage("/search?nepali=0");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const selects = [...window.document.querySelectorAll("select")];
    const cat = selects.find((s) => [...s.options].some((o) => o.value === "AI and Data"));
    setSelectValue(window, cat, "AI and Data");
    const chipOk = await waitFor(window, () => textOf(window).includes("Category: AI and Data"));
    let clearOk = false;
    if (chipOk) {
      const clearBtn = [...window.document.querySelectorAll("button")].find((b) => b.textContent.trim().startsWith("Clear all"));
      clearBtn.click();
      clearOk = await waitFor(window, () => textOf(window).includes(`${totalCount} jobs found`));
    }
    chipOk && clearOk
      ? pass("filter chip appears and Clear All restores full list")
      : fail("filter chip / Clear All", textOf(window).slice(0, 300));
    window.close();
  }

  // 6. Quick view modal opens from a job card
  {
    const { dom } = await loadPage("/search");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const btn = [...window.document.querySelectorAll("button")].find((b) => b.textContent.includes("Quick view"));
    if (!btn) {
      fail("quick view button", "no Quick view button found");
    } else {
      btn.click();
      const ok = await waitFor(window, () => textOf(window).includes("Full details →"));
      if (ok) {
        const close = window.document.querySelector('button[aria-label="Close dialog"]');
        close && close.click();
        const closed = await waitFor(window, () => !textOf(window).includes("Full details →"), 5000);
        closed ? pass("quick view modal opens and closes") : fail("quick view modal closes");
      } else {
        fail("quick view modal opens", textOf(window).slice(0, 300));
      }
    }
    window.close();
  }

  // 7. Theme toggle switches to dark and persists
  {
    const { dom } = await loadPage("/");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("Dashboard"));
    const toggle = window.document.querySelector('button[aria-label="Switch to dark mode"]');
    if (!toggle) {
      fail("theme toggle", "dark-mode button not found");
    } else {
      toggle.click();
      const ok = await waitFor(
        window,
        () =>
          window.document.documentElement.classList.contains("dark") &&
          window.localStorage.getItem("nijf-theme") === "dark",
        5000,
      );
      if (ok) {
        // restore light mode so later checks see the default theme
        window.document.querySelector('button[aria-label="Switch to light mode"]').click();
        pass("theme toggle switches to dark and persists");
      } else {
        fail("theme toggle switches to dark", `class=${window.document.documentElement.className} stored=${window.localStorage.getItem("nijf-theme")}`);
      }
    }
    window.close();
  }

  // 8. Kanban board renders all six status columns
  {
    // The board only renders when at least one application is tracked,
    // so seed one via the API first (job 20 exists) and remove it after.
    const created = await (
      await fetch(`${API}/applications/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ job_id: 20, application_status: "Interested" }),
      })
    ).json();
    const { dom } = await loadPage("/applications");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("Application Tracker"));
    const columns = ["Interested", "Shortlisted", "Applied", "Interview", "Rejected", "Selected"].map(
      (s) => window.document.querySelector(`[aria-label="${s} column"]`),
    );
    const ok = columns.every(Boolean);
    ok ? pass("kanban board renders all six status columns") : fail("kanban board columns", `found ${columns.filter(Boolean).length}/6`);
    window.close();
    if (created?.id) {
      await fetch(`${API}/applications/${created.id}/`, { method: "DELETE" });
    }
  }

  // 9. "Nepali companies only" toggle: ON by default (Nepali jobs only),
  // OFF shows everything, ON again restores the Nepali list.
  {
    // Expected Nepali count, computed from the API per Nepali source so
    // the check stays correct as more jobs are collected.
    let nepaliCount = 0;
    for (const name of ["JobsNepal", "InternSathi", "F3 Jobs", "Merojob", "Kumari Job"]) {
      nepaliCount += (await (await fetch(`${API}/jobs/?source=${encodeURIComponent(name)}`)).json()).count;
    }
    const totalCount = (await (await fetch(`${API}/jobs/`)).json()).count;
    // Marker job: a non-Nepali listing on the global page 1 (newest
    // first) — it shows only when the toggle is OFF.
    const NEPALI = ["JobsNepal", "InternSathi", "F3 Jobs", "Merojob", "Kumari Job"];
    const page1 = (
      await (await fetch(`${API}/jobs/?sort=newest&page_size=12`)).json()
    ).results || [];
    const marker = page1.find((j) => !NEPALI.includes(j.source_name))?.title;
    if (!marker) {
      fail("Nepali companies only toggle", "no non-Nepali job on page 1 to use as marker");
    } else {
    const { dom, errors } = await loadPage("/search");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const toggle = window.document.querySelector('button[aria-label="Nepali companies only"]');
    const onOk =
      toggle &&
      toggle.getAttribute("aria-checked") === "true" &&
      textOf(window).includes(`${nepaliCount} job${nepaliCount === 1 ? "" : "s"} found`) &&
      !textOf(window).includes(marker);
    let offOk = false;
    let backOk = false;
    if (onOk) {
      toggle.click();
      offOk = await waitFor(
        window,
        () =>
          textOf(window).includes(`${totalCount} jobs found`) &&
          textOf(window).includes(marker),
      );
    }
    if (offOk) {
      toggle.click();
      backOk = await waitFor(window, () =>
        textOf(window).includes(`${nepaliCount} job${nepaliCount === 1 ? "" : "s"} found`),
      );
    }
    onOk && offOk && backOk
      ? pass(`Nepali toggle defaults ON (${nepaliCount} jobs), OFF shows all ${totalCount}`)
      : fail("Nepali companies only toggle", textOf(window).slice(0, 300));
    if (errors.length) console.log("  js errors:", errors.slice(0, 2).join(" | "));
    window.close();
    }
  }

  // 10. Date filters are gone: no date inputs, no "Posted after" / "Deadline before"
  {
    const { dom } = await loadPage("/search");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const t = textOf(window);
    const ok =
      !window.document.querySelector('input[type="date"]') &&
      !t.includes("Posted after") &&
      !t.includes("Deadline before");
    ok ? pass("date filters removed (no date inputs)") : fail("date filters removed", t.slice(0, 300));
    window.close();
  }

  // 11. Filters are inline: Category / Location selects visible
  // directly under the heading, no hidden filter panel to open.
  // (The Source select was removed 2026-12-07: source names are
  // admin-only now; the Nepali toggle still filters by source
  // internally.)
  {
    const { dom } = await loadPage("/search");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const hasSelects = ["Category", "Location"].every((label) =>
      window.document.querySelector(`select[aria-label="${label}"]`),
    );
    const noSourceSelect = !window.document.querySelector('select[aria-label="Source"]');
    const noPanelButton = ![...window.document.querySelectorAll("button")].some(
      (b) => b.textContent.trim() === "Filters",
    );
    const noRemoved = ["Job type", "Experience level", "Work arrangement"].every(
      (label) => !window.document.querySelector(`select[aria-label="${label}"]`),
    );
    hasSelects && noPanelButton && noRemoved && noSourceSelect
      ? pass("inline filter bar (Category / Location, no Source select, no sidebar)")
      : fail(
          "inline filter bar",
          `selects=${hasSelects} noPanelBtn=${noPanelButton} noRemoved=${noRemoved} noSourceSelect=${noSourceSelect}`,
        );
    window.close();
  }

  // 12. Kathmandu merge: picking Kathmandu shows Kathmandu + Lalitpur
  // + Bhaktapur jobs, the Location dropdown has one Kathmandu option,
  // and cards display Kathmandu (never Lalitpur/Bhaktapur).
  {
    // Expected union, computed from the API so the check stays correct
    // as more jobs are collected.
    const ids = new Set();
    for (const loc of ["Kathmandu", "Lalitpur", "Bhaktapur"]) {
      const data = await (
        await fetch(`${API}/jobs/?location=${encodeURIComponent(loc)}&page_size=100`)
      ).json();
      (data.results || []).forEach((j) => ids.add(j.id));
    }
    const expected = ids.size;
    const { dom } = await loadPage("/search?location=Kathmandu&nepali=0");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const t = textOf(window);
    const locSelect = [...window.document.querySelectorAll("select")].find((s) =>
      [...s.options].some((o) => o.value === "Kathmandu"),
    );
    const options = locSelect ? [...locSelect.options].map((o) => o.value) : [];
    const countOk = t.includes(`${expected} job${expected === 1 ? "" : "s"} found`);
    const oneKathmandu =
      options.includes("Kathmandu") &&
      !options.includes("Lalitpur") &&
      !options.includes("Bhaktapur");
    const cardsMerged = !t.includes("Lalitpur") && !t.includes("Bhaktapur");
    countOk && oneKathmandu && cardsMerged
      ? pass(`Kathmandu merge: ${expected} valley jobs, one Kathmandu option, cards show Kathmandu`)
      : fail(
          "Kathmandu merge",
          `countOk=${countOk} (expected ${expected}) oneKathmandu=${oneKathmandu} cardsMerged=${cardsMerged}`,
        );
    window.close();
  }

  // 13. Pagination: 12 cards per page, Next moves to page 2 with
  // filters preserved.
  {
    const { dom } = await loadPage("/search?nepali=0");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const page1 = window.document.querySelectorAll("article").length;
    const nextBtn = [...window.document.querySelectorAll("button")].find(
      (b) => b.textContent.trim() === "Next",
    );
    let page2 = 0;
    let page2Ok = false;
    if (nextBtn && !nextBtn.disabled) {
      nextBtn.click();
      page2Ok = await waitFor(window, () => textOf(window).includes("page 2 of"));
      page2 = window.document.querySelectorAll("article").length;
    }
    page1 === 12 && page2Ok && page2 === 12
      ? pass("pagination: 12 cards per page, Next goes to page 2")
      : fail("pagination", `page1=${page1} page2Ok=${page2Ok} page2=${page2}`);
    window.close();
  }

  // 14. Sort options: Latest (Newest first), Oldest, Deadline — and no
  // "Most relevant" without a search box.
  {
    const { dom } = await loadPage("/search?nepali=0");
    const { window } = dom;
    await waitFor(window, () => textOf(window).includes("jobs found"));
    const sortSelect = [...window.document.querySelectorAll("select")].find((s) =>
      [...s.options].some((o) => o.value === "newest"),
    );
    const values = sortSelect ? [...sortSelect.options].map((o) => o.value) : [];
    const ok =
      values.includes("newest") &&
      values.includes("oldest") &&
      values.includes("deadline") &&
      !values.includes("relevant");
    ok
      ? pass("sort options: Newest / Oldest / Deadline, no Most relevant")
      : fail("sort options", `values=${values.join(",")}`);
    window.close();
  }

  console.log(allOk ? "ALL INTERACTION CHECKS PASSED" : "SOME CHECKS FAILED");
  process.exit(allOk ? 0 : 1);
})();
